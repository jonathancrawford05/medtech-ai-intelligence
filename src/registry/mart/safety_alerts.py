"""New recalls and adverse events on the mortality mart's devices (ADR 0032). Offline.

`silver_device_safety` says what is known today. This says what has changed: each recall or
report is recorded once in the append-only `gold_safety_alerts`, and again only when a
person accepts its link or FDA publishes a different recall class.

Whether a record is new is read from bronze, not from when this last ran. A record already
in the first pull that checked a device is the ``baseline``: old news when we started
looking. So neither the first run nor a newly confirmed device floods the alerts, and a
late run still finds what came between two pulls.

A report is an allegation. Links still waiting for review are included and say so: a
serious recall must not wait, unseen, for someone to run `review-safety`.
"""

from __future__ import annotations

import datetime as dt
import json
import logging
from collections import defaultdict
from collections.abc import Iterable, Mapping
from typing import Any

from registry.config.settings import Settings, get_settings
from registry.ingest.openfda_safety import BRONZE_TABLE, listed_numbers, parse_number
from registry.mart.mortality_relevant import MART_TABLE
from registry.schemas import (
    BronzeOpenFdaSafetyRecord,
    DeviceEventRecord,
    DeviceRecallRecord,
    SafetyAlertRecord,
    spark_schema_for,
)
from registry.transform.safety_links import EVENTS_TABLE, RECALLS_TABLE, SUMMARY_TABLE

logger = logging.getLogger(__name__)

TABLE = "gold_safety_alerts"

Key = tuple[str, str, str]  # submission number, "recall" or "event", record


def first_sightings(
    pulls: Iterable[BronzeOpenFdaSafetyRecord], devices: Iterable[str]
) -> tuple[dict[tuple[str, str], dt.datetime], dict[Key, dt.datetime]]:
    """When each device was first checked, and when each record was first seen for it."""
    wanted = set(devices)
    checked: dict[tuple[str, str], dt.datetime] = {}
    seen: dict[Key, dt.datetime] = {}
    for pull in sorted(pulls, key=lambda p: p.fetched_at):
        if pull.source == "enforcement":
            continue
        asked = wanted & set(pull.submissions_checked)
        if not asked:
            continue
        for submission in asked:
            checked.setdefault((submission, pull.source), pull.fetched_at)
        by_base: dict[str, list[str]] = defaultdict(list)
        for submission in asked:
            if number := parse_number(submission):
                by_base[number.base].append(submission)
        for record in map(json.loads, pull.records):
            if pull.source == "event":  # the search was for this device
                key, named = record["mdr_report_key"], asked
            else:
                key = record["product_res_number"]
                named = {s for n in listed_numbers(record) for s in by_base.get(n.base, [])}
            for submission in named:
                seen.setdefault((submission, pull.source, key), pull.fetched_at)
    return checked, seen


def _changes(
    current: dict[str, Any], last: Any | None, known_class: str | None, *, baseline: bool
) -> list[str]:
    """What is worth recording about this link, given its last row and last known class."""
    if last is None:
        return ["baseline" if baseline else "new"]
    changes = []
    if last.link_status == "needs_review" and current["link_status"] == "accepted":
        changes.append("link_accepted")
    # A class that goes missing is a gap in the enforcement file, not news.
    if current["recall_class"] not in (None, known_class):
        changes.append("recall_class_changed")
    return changes


def _facts(row: DeviceRecallRecord | DeviceEventRecord) -> dict[str, Any]:
    if isinstance(row, DeviceRecallRecord):
        own = {
            "kind": "recall",
            "record": row.recall_number,
            "recall_class": row.recall_class,
            "event_type": None,
            "record_date": row.date_initiated,
            "description": row.reason,
        }
    else:
        own = {
            "kind": "event",
            "record": row.report_key,
            "recall_class": None,
            "event_type": row.event_type,
            "record_date": row.date_received,
            "description": "; ".join(row.product_problems) or None,
        }
    return own | {
        "submission_number": row.submission_number,
        "link_status": row.link_status,
        "predates_clearance": row.predates_clearance,
        "source_last_updated": row.source_last_updated,
        "source_snapshot_id": row.source_snapshot_id,
    }


def build(
    recalls: Iterable[DeviceRecallRecord],
    events: Iterable[DeviceEventRecord],
    pulls: Iterable[BronzeOpenFdaSafetyRecord],
    devices: Mapping[str, tuple[str, str | None]],
    recorded: Iterable[Any],
    *,
    now: dt.datetime,
) -> list[SafetyAlertRecord]:
    """The rows to append. ``devices`` is the mart: submission number to name and company."""
    last: dict[Key, Any] = {}
    known_class: dict[Key, str] = {}  # kept when a later row has none
    for row in sorted(recorded, key=lambda r: r.detected_at):
        key = (row.submission_number, row.kind, row.record)
        last[key] = row
        if row.recall_class:
            known_class[key] = row.recall_class
    checked, seen = first_sightings(pulls, devices)

    found = []
    for facts in map(_facts, [*recalls, *events]):
        submission = facts["submission_number"]
        if submission not in devices or facts["link_status"] == "rejected":
            continue
        key = (submission, facts["kind"], facts["record"])
        first_seen = seen[key]
        changes = _changes(
            facts,
            last.get(key),
            known_class.get(key),
            baseline=first_seen == checked[(submission, facts["kind"])],
        )
        name, company = devices[submission]
        found.extend(
            SafetyAlertRecord(
                **facts,
                detected_at=now,
                first_seen_at=first_seen,
                change=change,
                device_name=name,
                company=company,
                previous_recall_class=known_class.get(key),
            )
            for change in changes
        )
    return found


def _serious_first(row: Any) -> tuple:
    rank = {"death": 0, "I": 0, "injury": 1, "II": 1}.get(
        row.recall_class or (row.event_type or "").lower(), 2
    )
    return rank, row.submission_number, row.kind, row.record


_WORDS = {
    "new": "new",
    "link_accepted": "link accepted by a person",
    "recall_class_changed": "recall class changed",
}


def alert_lines(rows: Iterable[Any]) -> list[str]:
    """Alerts for a person to read, the most serious first. Baseline rows are only counted."""
    rows = list(rows)
    alerts = sorted((r for r in rows if r.change != "baseline"), key=_serious_first)
    lines = []
    if baseline := len(rows) - len(alerts):
        lines.append(f"  {baseline:,} record(s) already there when a device was first checked")
    if not alerts:
        return [
            *lines,
            "  Nothing new. That is not evidence that a device is safe.",
        ]
    for r in alerts:
        what = f"Class {r.recall_class or 'unknown'}" if r.kind == "recall" else r.event_type
        notes = [_WORDS[r.change]]
        if r.change == "recall_class_changed":
            notes.append(f"was {r.previous_recall_class or 'unknown'}")
        if r.link_status == "needs_review":
            notes.append("link not confirmed: see review-safety")
        if r.predates_clearance:
            notes.append("dated before this clearance")
        lines.append(
            f"  {r.submission_number} {' '.join(r.device_name.split())[:50]}\n"
            f"      {r.kind} {r.record}  {what or 'type not given'}  "
            f"{r.record_date or 'no date'}  [{'; '.join(notes)}]\n"
            f"      {' '.join((r.description or 'no description').split())[:160]}"
        )
    lines.append("  A report is an allegation, not proof that the device caused anything.")
    return lines


def run(
    spark, settings: Settings | None = None, *, now: dt.datetime | None = None
) -> list[SafetyAlertRecord]:
    """Append what is new since the last run. Running it again appends nothing."""
    from registry import tables

    settings = settings or get_settings()
    for name, command in (
        (MART_TABLE, "build-mart"),
        (BRONZE_TABLE, "fetch-safety"),
        (SUMMARY_TABLE, "build-safety"),
    ):
        if not tables.table_exists(spark, settings, name):
            raise ValueError(f"No {name} table yet. Run: uv run registry {command}")

    def read(name: str) -> list[Any]:
        return tables.read_table(spark, settings, name).collect()

    pulls = [BronzeOpenFdaSafetyRecord(**row.asDict()) for row in read(BRONZE_TABLE)]
    newest = max((p.fetched_at for p in pulls if p.source == "recall"), default=None)
    built_from = max(
        (s.recalls_checked_at for s in read(SUMMARY_TABLE) if s.recalls_checked_at), default=None
    )
    if newest != built_from:
        raise ValueError(
            "The safety links are older than the newest pull, so nothing new would show. "
            "Run: uv run registry build-safety"
        )

    found = build(
        [DeviceRecallRecord(**r.asDict()) for r in read(RECALLS_TABLE)],
        [DeviceEventRecord(**r.asDict()) for r in read(EVENTS_TABLE)],
        pulls,
        {
            r.submission_number: (r.device_name, r.applicant_resolved or r.applicant_raw)
            for r in read(MART_TABLE)
        },
        read(TABLE) if tables.table_exists(spark, settings, TABLE) else [],
        now=now or dt.datetime.now(dt.UTC).replace(tzinfo=None),
    )
    # An empty first run still makes the table, as the leads do (ADR 0017).
    if found or not tables.table_exists(spark, settings, TABLE):
        df = spark.createDataFrame(
            [r.model_dump() for r in found], spark_schema_for(SafetyAlertRecord)
        )
        tables.write_table(df, settings, TABLE, mode="append", merge_schema=True)
    logger.info("Recorded %d safety alert row(s)", len(found))
    return found
