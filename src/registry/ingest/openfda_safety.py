"""Pull recalls and adverse events from openFDA into bronze (ADR 0028).

Recalls cover every silver device and come from the bulk file: one download answers for
all of them. It is about 1.5 GB of JSON once unzipped, so it is read as a stream and
only the recalls listing one of our numbers are kept. The recall file has no class;
that comes from the enforcement file, joined later on the recall number.

Adverse events cover the mortality-confirmed devices only, one search each.

Both change after they are published, so nothing here uses the client's cache. Every
pull is a dated row in ``bronze_openfda_safety``, including one that found nothing. A
short or refused read raises: it must never be stored as a smaller count.

Reading meaning out of the records, and deciding which links to accept, is
`registry.transform.safety_links`' job.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import logging
import re
import tempfile
import zipfile
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from io import TextIOWrapper
from typing import IO, Any

import httpx

from registry.config.settings import Settings, get_settings
from registry.ingest.openfda_client import OpenFdaClient, OpenFdaError, OpenFdaUnavailableError
from registry.schemas import BronzeOpenFdaSafetyRecord, SafetySource

logger = logging.getLogger(__name__)

BRONZE_TABLE = "bronze_openfda_safety"
EVENT_PATH = "/device/event.json"

# Not stored. openFDA adds every number and establishment that shares the record's product
# code, which is most of the file and says nothing about the recalled device. The prefix
# covers a named contact person's details in event reports. `code_info` is every lot and
# serial number recalled: it was over nine tenths of a stored pull.
_DROPPED_OPENFDA = ("k_number", "pma_number", "registration_number", "fei_number")
_DROPPED_FIELDS = frozenset({"code_info", "more_code_info"})
_DROPPED_PREFIX = "manufacturer_contact_"

_NUMBER = re.compile(r"(?:PMA-)?(K\d{6}|DEN\d{6}|P\d{6})(?!\d)(.*)")
# "S5", "S005" and "SO05" (a letter O typed for a zero) are one supplement.
_SUPPLEMENT = re.compile(r"[/-]?([A-Z])([O\d]+)/?")


@dataclass(frozen=True)
class ListedNumber:
    """A submission number as a source wrote it, split for matching."""

    raw: str
    base: str
    supplement: str  # "" when none is stated


def parse_number(raw: str | None) -> ListedNumber | None:
    """Read one submission number, or ``None`` when it is not one.

    The FDA files spell PMA supplements many ways: ``P980016S713``, ``P980016/S37``,
    ``P010032-S023``, ``P050052/SO52``. An unreadable suffix is kept as it is, so it can
    never pass for the bare number. A malformed number is dropped, not guessed at.
    """
    match = _NUMBER.fullmatch((raw or "").strip().upper())
    if match is None:
        return None
    base, suffix = match.groups()
    if supplement := _SUPPLEMENT.fullmatch(suffix):
        letter, digits = supplement.groups()
        suffix = f"{letter}{int(digits.replace('O', '0')):03d}"
    return ListedNumber(raw=str(raw), base=base, supplement=suffix)


def stream_results(file: IO[bytes], *, chunk_chars: int = 1 << 20) -> Iterator[dict[str, Any]]:
    """Yield the ``results`` of a zipped openFDA bulk file, one record at a time."""
    decoder = json.JSONDecoder()
    with zipfile.ZipFile(file) as archive:
        for name in archive.namelist():
            with archive.open(name) as raw, TextIOWrapper(raw, encoding="utf-8") as text:
                yield from _stream_array(text, decoder, chunk_chars, name)


def _stream_array(
    text: TextIOWrapper, decoder: json.JSONDecoder, chunk_chars: int, name: str
) -> Iterator[dict[str, Any]]:
    buffer = ""

    def more() -> None:
        nonlocal buffer
        chunk = text.read(chunk_chars)
        if not chunk:
            raise OpenFdaError(f"{name} ended before its results did")
        buffer += chunk

    # `meta` has a "results" too, but that one is an object, not a list.
    while (start := re.search(r'"results"\s*:\s*\[', buffer)) is None:
        more()
    buffer = buffer[start.end() :]
    while True:
        buffer = buffer.lstrip(" \r\n\t,")
        if buffer.startswith("]"):
            return
        try:
            record, end = decoder.raw_decode(buffer)
        except json.JSONDecodeError:
            more()
            continue
        yield record
        buffer = buffer[end:]


@dataclass(frozen=True)
class BulkFiles:
    """What openFDA's download index says about one dataset."""

    urls: list[str]
    records: int
    export_date: dt.date


def bulk_files(http: httpx.Client, settings: Settings, dataset: str) -> BulkFiles:
    """Look up a device dataset's bulk files, refusing any on an unexpected host."""
    response = http.get(f"{settings.openfda_base_url}/download.json")
    response.raise_for_status()
    entry = response.json()["results"]["device"][dataset]
    urls = [part["file"] for part in entry["partitions"]]
    allowed = settings.openfda_download_base_url.rstrip("/") + "/"
    for url in urls:
        if not url.startswith(allowed):
            raise OpenFdaError(f"openFDA's index lists a file outside {allowed}: {url}")
    return BulkFiles(urls, entry["total_records"], dt.date.fromisoformat(entry["export_date"]))


def _stream_dataset(http: httpx.Client, files: BulkFiles, dataset: str) -> Iterator[dict[str, Any]]:
    """Every record of a dataset, checked against the index's count at the end."""
    seen = 0
    for url in files.urls:
        # A zip's directory is at its end, so it has to be on disk to be read.
        with tempfile.TemporaryFile() as file:
            logger.info("Downloading %s", url)
            with http.stream("GET", url) as response:
                response.raise_for_status()
                for chunk in response.iter_bytes():
                    file.write(chunk)
            file.seek(0)
            for record in stream_results(file):
                seen += 1
                yield record
    if seen != files.records:
        raise OpenFdaError(
            f"The {dataset} file held {seen} records, but the index says {files.records}; "
            "not storing a partial pull"
        )


def _slim(record: dict[str, Any]) -> dict[str, Any]:
    kept = {
        k: v
        for k, v in record.items()
        if k not in _DROPPED_FIELDS and not k.startswith(_DROPPED_PREFIX)
    }
    if isinstance(kept.get("openfda"), dict):
        kept["openfda"] = {k: v for k, v in kept["openfda"].items() if k not in _DROPPED_OPENFDA}
    return kept


def pull_record(
    *,
    source: SafetySource,
    query: str,
    submissions: list[str],
    total: int,
    records: Iterable[dict[str, Any]],
    last_updated: dt.date | None,
    now: dt.datetime,
) -> BronzeOpenFdaSafetyRecord:
    rows = [json.dumps(_slim(r), sort_keys=True, ensure_ascii=False) for r in records]
    digest = hashlib.sha256("\n".join([source, query, *rows]).encode()).hexdigest()
    return BronzeOpenFdaSafetyRecord(
        source=source,
        query=query,
        submissions_checked=submissions,
        total_available=total,
        records=rows,
        source_last_updated=last_updated,
        fetched_at=now,
        ingested_at=now,
        source_snapshot_id=digest[:16],
    )


def pull_recalls(
    settings: Settings, submissions: list[str], *, now: dt.datetime
) -> tuple[BronzeOpenFdaSafetyRecord, BronzeOpenFdaSafetyRecord]:
    """The recalls listing any of ``submissions``, and those recalls' enforcement records.

    A PMA matches here on its base number, so another supplement's recall is kept for
    `safety_links` to mark rather than lost.
    """
    try:
        return _pull_recalls(settings, submissions, now)
    except httpx.HTTPError as exc:
        raise OpenFdaUnavailableError(f"The openFDA bulk download failed: {exc}") from exc


def _pull_recalls(
    settings: Settings, submissions: list[str], now: dt.datetime
) -> tuple[BronzeOpenFdaSafetyRecord, BronzeOpenFdaSafetyRecord]:
    bases = {number.base for s in submissions if (number := parse_number(s))}
    with httpx.Client(
        timeout=settings.http_timeout_seconds,
        headers={"User-Agent": settings.http_user_agent},
        follow_redirects=False,
    ) as http:
        files = bulk_files(http, settings, "recall")
        recalls = [
            record
            for record in _stream_dataset(http, files, "recall")
            if any(n.base in bases for n in listed_numbers(record))
        ]
        recall_pull = pull_record(
            source="recall",
            query=" ".join(files.urls),
            submissions=submissions,
            total=files.records,
            records=recalls,
            last_updated=files.export_date,
            now=now,
        )
        wanted = {r["product_res_number"] for r in recalls}
        files = bulk_files(http, settings, "enforcement")
        enforcement = [
            record
            for record in _stream_dataset(http, files, "enforcement")
            if record.get("recall_number") in wanted
        ]
    enforcement_pull = pull_record(
        source="enforcement",
        query=" ".join(files.urls),
        submissions=[],
        total=files.records,
        records=enforcement,
        last_updated=files.export_date,
        now=now,
    )
    return recall_pull, enforcement_pull


def listed_numbers(recall: dict[str, Any]) -> list[ListedNumber]:
    """The submission numbers a recall lists, malformed ones left out."""
    raw = [*(recall.get("k_numbers") or []), *(recall.get("pma_numbers") or [])]
    return [number for r in raw if (number := parse_number(r))]


def pull_events(
    client: OpenFdaClient, submissions: Iterable[str], *, now: dt.datetime
) -> list[BronzeOpenFdaSafetyRecord]:
    """One pull per submission, reports or not.

    Reports mostly carry a PMA's bare number, so a supplement is searched by its base:
    ``P980016/S939`` finds nothing where ``P980016`` finds 43,040 (finding 0033).
    """
    pulls = []
    for submission in submissions:
        number = parse_number(submission)
        if number is None:
            raise ValueError(f"not a submission number: {submission!r}")
        search = f'pma_pmn_number:"{number.base}"'
        found = client.search_all(EVENT_PATH, search, key="mdr_report_key")
        pulls.append(
            pull_record(
                source="event",
                query=search,
                submissions=[submission],
                total=found.total,
                records=found.results,
                last_updated=found.last_updated,
                now=now,
            )
        )
    return pulls


def append(spark, settings: Settings, pulls: list[BronzeOpenFdaSafetyRecord]) -> None:
    from registry import tables
    from registry.schemas import spark_schema_for

    df = spark.createDataFrame(
        [p.model_dump() for p in pulls], spark_schema_for(BronzeOpenFdaSafetyRecord)
    )
    tables.write_table(df, settings, BRONZE_TABLE, mode="append")


def run(spark, settings: Settings | None = None) -> list[BronzeOpenFdaSafetyRecord]:
    """Pull both sources and append them in one write, so a failure stores nothing."""
    from registry import tables
    from registry.mart.mortality_relevant import MART_TABLE

    settings = settings or get_settings()
    for table, command in (("silver_devices", "build-silver"), (MART_TABLE, "build-mart")):
        if not tables.table_exists(spark, settings, table):
            raise ValueError(f"No {table} table yet. Run: uv run registry {command}")

    def numbers(table: str) -> list[str]:
        rows = tables.read_table(spark, settings, table).select("submission_number").collect()
        return sorted({r["submission_number"] for r in rows})

    now = dt.datetime.now(dt.UTC).replace(tzinfo=None)
    with OpenFdaClient(settings) as client:
        events = pull_events(client, numbers(MART_TABLE), now=now)
    pulls = [*pull_recalls(settings, numbers("silver_devices"), now=now), *events]
    append(spark, settings, pulls)
    return pulls
