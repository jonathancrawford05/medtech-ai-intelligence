"""Link recalls and adverse events to devices, and count them (ADR 0028 to 0030). Offline.

A submission number in a recall or a report is typed by hand and is sometimes someone
else's: three reports naming Siemens' ``K183268`` are about an Arthrex implant. So a
shared number is accepted only when the maker or the brand agrees too. A matching product
code is recorded but is not enough: four codes cover over 40% of the list (ADR 0029).
Everything else is kept as ``needs_review``: never joined silently, never dropped.

A PMA covers a whole product family. When only the base number is shared, the record
names another supplement or none, and maker and product code agree across the family
whichever product it is about. Those links (``pma_base``) always go to review.

A person's decision (`safety_decisions`) settles a link whatever the rule says.
"""

from __future__ import annotations

import datetime as dt
import json
import logging
import re
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from typing import Any

from registry.config.settings import Settings, get_settings
from registry.ingest.openfda_safety import (
    BRONZE_TABLE,
    ListedNumber,
    listed_numbers,
    parse_number,
)
from registry.schemas import (
    BronzeOpenFdaSafetyRecord,
    DeviceEventRecord,
    DeviceRecallRecord,
    DeviceSafetyRecord,
    SafetyLinkMethod,
    SafetyLinkStatus,
    SafetyStatus,
)
from registry.transform.company_resolution import CompanyLookup, normalise
from registry.transform.company_resolution import load as load_company_lookup
from registry.transform.safety_decisions import Decisions
from registry.transform.safety_decisions import load as load_decisions

__all__ = ["build", "link", "load_company_lookup", "load_decisions", "run", "schema_of"]

logger = logging.getLogger(__name__)

RECALLS_TABLE = "silver_device_recalls"
EVENTS_TABLE = "silver_device_events"
SUMMARY_TABLE = "silver_device_safety"

# First words many unrelated makers share: with one of these, two words must agree.
_GENERIC_MAKER_WORDS = frozenset(
    [
        "advanced",
        "ai",
        "american",
        "beijing",
        "bio",
        "digital",
        "first",
        "general",
        "global",
        "hangzhou",
        "intelligent",
        "international",
        "medical",
        "national",
        "new",
        "precision",
        "quantitative",
        "shanghai",
        "shenzhen",
        "smart",
        "st",
        "surgical",
        "suzhou",
        "the",
        "united",
        "universal",
        "wuhan",
        "xiamen",
    ]
)
# Words that name a kind of product. A name made only of these identifies nothing.
_GENERIC_BRAND_WORDS = frozenset(
    [
        "ai",
        "analysis",
        "and",
        "assist",
        "cad",
        "cardiac",
        "computed",
        "ct",
        "detection",
        "device",
        "diagnostic",
        "digital",
        "for",
        "image",
        "imaging",
        "medical",
        "mr",
        "mri",
        "monitor",
        "of",
        "platform",
        "pro",
        "processing",
        "scanner",
        "software",
        "suite",
        "system",
        "systems",
        "the",
        "tomography",
        "ultrasound",
        "version",
        "with",
        "x",
        "ray",
        "xray",
    ]
)
_WORD = re.compile(r"[a-z0-9]+")
_NAME_SEPARATOR = re.compile(r"[,;/|()]")

_CLASSES = {"Class I": "I", "Class II": "II", "Class III": "III"}


@dataclass(frozen=True)
class Device:
    """What the link rule needs to know about one silver device."""

    submission_number: str
    device_name: str
    makers: tuple[str, ...]  # every spelling we hold of the applicant
    product_code: str
    decision_date: dt.date


@dataclass(frozen=True)
class Source:
    """What one recall or report says about itself."""

    numbers: list[ListedNumber]
    makers: list[str]
    brands: list[str]
    product_codes: list[str]


@dataclass(frozen=True)
class Link:
    listed: list[str]
    method: SafetyLinkMethod
    status: SafetyLinkStatus
    agrees_on: list[str]


def _link_fields(submission: str, record: str, found: Link, decisions: Decisions) -> dict[str, Any]:
    """The link columns of a row, settled by a person's decision where there is one."""
    fields: dict[str, Any] = {
        "submission_number": submission,
        "listed_numbers": found.listed,
        "link_method": found.method,
        "link_status": found.status,
        "link_agrees_on": found.agrees_on,
    }
    if made := decisions.get((submission, record)):
        fields |= {
            "link_status": "accepted" if made.decision == "accept" else "rejected",
            "link_decided_on": made.decided_on,
            "link_decision_reason": made.reason,
            "link_decision_source": made.source,
        }
    return fields


def _present(*values: Any) -> list[str]:
    return [v.strip() for v in values if isinstance(v, str) and v.strip()]


def recall_source(recall: Mapping[str, Any]) -> Source:
    return Source(
        numbers=listed_numbers(dict(recall)),
        makers=_present(recall.get("recalling_firm")),
        brands=_present(recall.get("product_description")),
        product_codes=_present(recall.get("product_code")),
    )


def event_source(event: Mapping[str, Any]) -> Source:
    devices = event.get("device") or []
    number = parse_number(event.get("pma_pmn_number"))
    return Source(
        numbers=[number] if number else [],
        makers=_present(
            *(d.get("manufacturer_d_name") for d in devices), event.get("manufacturer_g1_name")
        ),
        brands=_present(*(d.get("brand_name") for d in devices)),
        product_codes=_present(*(d.get("device_report_product_code") for d in devices)),
    )


def maker_agrees(ours: Iterable[str], theirs: Iterable[str], lookup: CompanyLookup) -> bool:
    """Same curated company, or the same leading name ("GE HEALTHCARE AUSTRIA GMBH")."""

    def keys(names: Iterable[str]) -> set[str]:
        found = set()
        for name in names:
            resolution = lookup.resolve(name)
            if resolution.matched:
                found.add(f"company:{resolution.resolved_name}")
            words = normalise(name).split()
            if not words:
                continue
            generic = words[0] in _GENERIC_MAKER_WORDS or len(words[0]) == 1
            found.add(" ".join(words[:2] if generic else words[:1]))
        return found

    return bool(keys(ours) & keys(theirs))


def brand_agrees(device_name: str, brands: Iterable[str]) -> bool:
    """One of the device's names appears whole in the other text, or the reverse."""

    def names(text: str) -> list[str]:
        phrases = [" ".join(_WORD.findall(p.lower())) for p in _NAME_SEPARATOR.split(text)]
        return [p for p in phrases if _identifies(p)]

    ours = names(device_name)
    whole = " ".join(_WORD.findall(device_name.lower()))
    for brand in brands:
        text = " ".join(_WORD.findall(brand.lower()))
        if any(f" {name} " in f" {text} " for name in ours):
            return True
        if _identifies(text) and f" {text} " in f" {whole} ":
            return True
    return False


def _identifies(phrase: str) -> bool:
    return any(len(w) >= 4 and w not in _GENERIC_BRAND_WORDS for w in phrase.split())


def link(device: Device, source: Source, lookup: CompanyLookup) -> Link | None:
    """How ``source`` ties to ``device``, or ``None`` when no number is shared."""
    ours = parse_number(device.submission_number)
    if ours is None:
        return None
    shared = [n for n in source.numbers if n.base == ours.base]
    if not shared:
        return None

    method: SafetyLinkMethod
    if not ours.base.startswith("P"):
        method = "k_number"
    elif own := [n for n in shared if n.supplement == ours.supplement]:
        method, shared = "pma_number", own
    else:
        method = "pma_base"

    agrees_on = []
    if maker_agrees(device.makers, source.makers, lookup):
        agrees_on.append("maker")
    if brand_agrees(device.device_name, source.brands):
        agrees_on.append("brand")
    if device.product_code.upper() in {c.upper() for c in source.product_codes}:
        agrees_on.append("product_code")
    accepted = bool({"maker", "brand"} & set(agrees_on)) and method != "pma_base"
    return Link(
        listed=[n.raw for n in shared],
        method=method,
        status="accepted" if accepted else "needs_review",
        agrees_on=agrees_on,
    )


def _date(raw: str | None) -> dt.date | None:
    """Recalls write ``2025-06-04``, events ``20230324``; anything else is unknown."""
    try:
        return dt.date.fromisoformat((raw or "").strip())
    except ValueError:
        return None


def _before(when: dt.date | None, decision: dt.date) -> bool | None:
    return None if when is None else when < decision


@dataclass
class Build:
    recalls: list[DeviceRecallRecord]
    events: list[DeviceEventRecord]
    summaries: list[DeviceSafetyRecord]
    # A mistyped decision, or a record openFDA no longer lists.
    unmatched_decisions: list[tuple[str, str]] = field(default_factory=list)


def build(
    pulls: Iterable[BronzeOpenFdaSafetyRecord],
    devices: Iterable[Device],
    lookup: CompanyLookup,
    *,
    now: dt.datetime,
    decisions: Decisions | None = None,
) -> Build:
    """Link the newest recall pull, and each device's newest event pull."""
    decisions = decisions or {}
    devices = sorted(devices, key=lambda d: d.submission_number)
    recall_pull: BronzeOpenFdaSafetyRecord | None = None
    enforcement_pull: BronzeOpenFdaSafetyRecord | None = None
    event_pulls: dict[str, BronzeOpenFdaSafetyRecord] = {}
    for pull in sorted(pulls, key=lambda p: p.fetched_at):
        if pull.source == "recall":
            recall_pull = pull
        elif pull.source == "enforcement":
            enforcement_pull = pull
        else:
            event_pulls.update(dict.fromkeys(pull.submissions_checked, pull))

    recalls = _recall_rows(recall_pull, enforcement_pull, devices, lookup, decisions)
    events = [
        row
        for device in devices
        if (pull := event_pulls.get(device.submission_number))
        for row in _event_rows(pull, device, lookup, decisions)
    ]
    recalls_by, events_by = defaultdict(list), defaultdict(list)
    for recall in recalls:
        recalls_by[recall.submission_number].append(recall)
    for event in events:
        events_by[event.submission_number].append(event)
    recall_checked = set(recall_pull.submissions_checked) if recall_pull else set()
    summaries = [
        _summary(
            d.submission_number,
            recall_pull if d.submission_number in recall_checked else None,
            recalls_by[d.submission_number],
            event_pulls.get(d.submission_number),
            events_by[d.submission_number],
            now,
        )
        for d in devices
    ]
    linked = {(r.submission_number, r.recall_number) for r in recalls}
    linked |= {(e.submission_number, e.report_key) for e in events}
    return Build(
        recalls=recalls,
        events=events,
        summaries=summaries,
        unmatched_decisions=sorted(set(decisions) - linked),
    )


def _recall_rows(
    pull: BronzeOpenFdaSafetyRecord | None,
    enforcement: BronzeOpenFdaSafetyRecord | None,
    devices: list[Device],
    lookup: CompanyLookup,
    decisions: Decisions,
) -> list[DeviceRecallRecord]:
    if pull is None:
        return []
    classes = {}
    for record in map(json.loads, enforcement.records if enforcement else []):
        classes[record["recall_number"]] = _CLASSES.get(record.get("classification"))
    checked = set(pull.submissions_checked)
    by_base: dict[str, list[Device]] = defaultdict(list)
    for device in devices:
        number = parse_number(device.submission_number)
        if number and device.submission_number in checked:
            by_base[number.base].append(device)

    rows = []
    for record in map(json.loads, pull.records):
        source = recall_source(record)
        initiated = _date(record.get("event_date_initiated"))
        for base in dict.fromkeys(n.base for n in source.numbers):
            for device in by_base[base]:
                found = link(device, source, lookup)
                assert found is not None  # they share `base`
                rows.append(
                    DeviceRecallRecord(
                        **_link_fields(
                            device.submission_number,
                            record["product_res_number"],
                            found,
                            decisions,
                        ),
                        predates_clearance=_before(initiated, device.decision_date),
                        recall_number=record["product_res_number"],
                        recall_event_id=record.get("res_event_number"),
                        recall_class=classes.get(record["product_res_number"]),
                        recall_status=record.get("recall_status"),
                        date_initiated=initiated,
                        date_posted=_date(record.get("event_date_posted")),
                        date_terminated=_date(record.get("event_date_terminated")),
                        recalling_firm=record.get("recalling_firm"),
                        product_code=record.get("product_code"),
                        product_description=record.get("product_description"),
                        reason=record.get("reason_for_recall"),
                        root_cause=record.get("root_cause_description"),
                        source_last_updated=pull.source_last_updated,
                        fetched_at=pull.fetched_at,
                        source_snapshot_id=pull.source_snapshot_id,
                    )
                )
    return rows


def _event_rows(
    pull: BronzeOpenFdaSafetyRecord, device: Device, lookup: CompanyLookup, decisions: Decisions
) -> list[DeviceEventRecord]:
    rows = []
    for record in map(json.loads, pull.records):
        source = event_source(record)
        # The search matched the number, so a report we cannot read it from is still about
        # this number: a person decides, and one odd report does not stop the build.
        found = link(device, source, lookup) or Link(
            listed=_present(record.get("pma_pmn_number")),
            method="pma_base" if device.submission_number.startswith("P") else "k_number",
            status="needs_review",
            agrees_on=[],
        )
        received = _date(record.get("date_received"))
        occurred = _date(record.get("date_of_event"))
        rows.append(
            DeviceEventRecord(
                **_link_fields(
                    device.submission_number, record["mdr_report_key"], found, decisions
                ),
                predates_clearance=_before(occurred or received, device.decision_date),
                report_key=record["mdr_report_key"],
                report_number=record.get("report_number"),
                event_type=record.get("event_type") or None,
                date_received=received,
                date_of_event=occurred,
                brand_name=next(iter(source.brands), None),
                manufacturer=next(iter(source.makers), None),
                product_code=next(iter(source.product_codes), None),
                product_problems=list(
                    dict.fromkeys(_present(*record.get("product_problems") or []))
                ),
                source_last_updated=pull.source_last_updated,
                fetched_at=pull.fetched_at,
                source_snapshot_id=pull.source_snapshot_id,
            )
        )
    return rows


def _status(checked: bool, links: Counter[SafetyLinkStatus]) -> SafetyStatus:
    if not checked:
        return "not_checked"
    if links["accepted"]:
        return "linked"
    if links["needs_review"]:
        return "needs_review_only"
    # The search found records, so this must not read "none_found".
    return "rejected_only" if links["rejected"] else "none_found"


def _span(dates: Iterable[dt.date | None]) -> tuple[dt.date | None, dt.date | None]:
    known = [d for d in dates if d is not None]
    return min(known, default=None), max(known, default=None)


def _summary(
    submission: str,
    recall_pull: BronzeOpenFdaSafetyRecord | None,
    recall_rows: list[DeviceRecallRecord],
    event_pull: BronzeOpenFdaSafetyRecord | None,
    event_rows: list[DeviceEventRecord],
    now: dt.datetime,
) -> DeviceSafetyRecord:
    values: dict[str, Any] = {}
    # `recall_rows` has one row per recall number for a single device, so rows count.
    recalls = [r for r in recall_rows if r.link_status == "accepted"]
    links = Counter(r.link_status for r in recall_rows)
    values["recalls_status"] = _status(recall_pull is not None, links)
    if recall_pull is not None:
        classes = Counter(r.recall_class for r in recalls)
        first, last = _span(r.date_initiated for r in recalls)
        values |= {
            "recalls_checked_at": recall_pull.fetched_at,
            "recalls_source_last_updated": recall_pull.source_last_updated,
            "recalls": len(recalls),
            "recall_events": len({r.recall_event_id for r in recalls}),
            "recalls_class_i": classes["I"],
            "recalls_class_ii": classes["II"],
            "recalls_class_iii": classes["III"],
            "recalls_class_unknown": classes[None],
            "recalls_predating_clearance": sum(bool(r.predates_clearance) for r in recalls),
            "recalls_needs_review": links["needs_review"],
            "recalls_rejected": links["rejected"],
            "first_recall_date": first,
            "last_recall_date": last,
        }

    events = [e for e in event_rows if e.link_status == "accepted"]
    links = Counter(e.link_status for e in event_rows)
    values["events_status"] = _status(event_pull is not None, links)
    if event_pull is not None:
        kinds = Counter((e.event_type or "").lower() for e in events)
        first, last = _span(e.date_received for e in events)
        named = kinds["death"] + kinds["injury"] + kinds["malfunction"]
        values |= {
            "events_checked_at": event_pull.fetched_at,
            "events_source_last_updated": event_pull.source_last_updated,
            "events": len(events),
            "deaths": kinds["death"],
            "injuries": kinds["injury"],
            "malfunctions": kinds["malfunction"],
            "other_events": len(events) - named,
            "events_predating_clearance": sum(bool(e.predates_clearance) for e in events),
            "events_needs_review": links["needs_review"],
            "events_rejected": links["rejected"],
            "first_event_date": first,
            "last_event_date": last,
        }
    return DeviceSafetyRecord(submission_number=submission, built_at=now, **values)


def read_devices(spark, settings: Settings) -> list[Device]:
    """Every silver device, with the applicant as the FDA list and openFDA spell it."""
    from registry import tables
    from registry.transform.enrichment import ENRICHMENT_TABLE

    openfda: dict[str, str | None] = {}
    if tables.table_exists(spark, settings, ENRICHMENT_TABLE):
        enrichment = tables.read_table(spark, settings, ENRICHMENT_TABLE)
        openfda = {
            r["submission_number"]: r["applicant_openfda"]
            for r in enrichment.select("submission_number", "applicant_openfda").collect()
        }
    return [
        Device(
            submission_number=r["submission_number"],
            device_name=r["device_name"],
            makers=tuple(
                _present(
                    r["applicant_raw"], r["applicant_resolved"], openfda.get(r["submission_number"])
                )
            ),
            product_code=r["product_code"],
            decision_date=r["decision_date"],
        )
        for r in tables.read_table(spark, settings, "silver_devices").collect()
    ]


def schema_of(table: str):
    from registry.schemas import TABLE_MODELS, spark_schema_for

    return spark_schema_for(TABLE_MODELS[table])


def run(spark, settings: Settings | None = None) -> Build:
    """Rebuild the three safety tables from bronze. Derived state, so it overwrites."""
    from registry import tables

    settings = settings or get_settings()
    if not tables.table_exists(spark, settings, BRONZE_TABLE):
        raise ValueError(f"No {BRONZE_TABLE} table yet. Run: uv run registry fetch-safety")
    pulls = [
        BronzeOpenFdaSafetyRecord(**row.asDict())
        for row in tables.read_table(spark, settings, BRONZE_TABLE).collect()
    ]
    built = build(
        pulls,
        read_devices(spark, settings),
        load_company_lookup(settings),
        now=dt.datetime.now(dt.UTC).replace(tzinfo=None),
        decisions=load_decisions(settings),
    )
    for name, rows in (
        (RECALLS_TABLE, built.recalls),
        (EVENTS_TABLE, built.events),
        (SUMMARY_TABLE, built.summaries),
    ):
        df = spark.createDataFrame([r.model_dump() for r in rows], schema_of(name))
        # Tables built before a column existed gain it here.
        tables.write_table(df, settings, name, mode="overwrite", merge_schema=True)
    return built
