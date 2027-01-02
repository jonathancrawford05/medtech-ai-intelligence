"""Curated critical illness definitions and judgements (ADR 0033).

`config/critical_illness_definitions.yaml` says what each condition's published definitions
turn on. `config/critical_illness_seed.yaml` says which devices could change whether, when or
at what stage such a condition is diagnosed. Both are written by hand.

A judgement names a mechanism, never an expected effect on claims.
"""

from __future__ import annotations

from typing import Annotated, get_args

from pydantic import Field, StringConstraints

from registry.config.settings import Settings, get_settings
from registry.schemas import (
    CI_CONDITIONS,
    CiCondition,
    CiMechanism,
    CiReview,
    CiSource,
    CiUsedIn,
    CriticalIllnessRecord,
)
from registry.transform.curated_yaml import CuratedEntry, PastDate, Text, load_entries

CI_TABLE = "silver_critical_illness_evidence"


class Definition(CuratedEntry):
    """What one published definition of a condition turns on, in our own words."""

    condition: CiCondition
    source: CiSource
    version: Text
    pages: Annotated[str, StringConstraints(pattern=r"^\d+(-\d+)?$")]
    turns_on: Text
    not_covered: list[Text] = Field(min_length=1)


class _Judgement(CuratedEntry):
    submission_number: Text
    condition: CiCondition
    relevant: bool = Field(strict=True)
    ci_mechanism: CiMechanism | None = None
    used_in: CiUsedIn | None = None
    definition_part: Text | None = None
    evidence_quote: Text
    source_url: Annotated[str, StringConstraints(pattern=r"^https://\S+$")]
    notes: Text | None = None
    review: CiReview
    reviewer: Text | None = None
    reviewed_on: PastDate | None = None


def load_definitions(settings: Settings | None = None) -> dict[str, dict[str, Definition]]:
    """Each condition's definitions, by source. Every condition needs one from each."""
    path = (settings or get_settings()).critical_illness_definitions_path
    found: dict[str, dict[str, Definition]] = {condition: {} for condition in CI_CONDITIONS}
    for entry in load_entries(path, "definitions", Definition):
        if entry.source in found[entry.condition]:
            raise ValueError(f"{path}: {entry.condition} / {entry.source} is there twice.")
        found[entry.condition][entry.source] = entry
    for condition, by_source in found.items():
        for source in get_args(CiSource):
            if source not in by_source:
                raise ValueError(f"{path}: {condition} has no definition from {source}.")
    return found


def load(settings: Settings | None = None) -> list[CriticalIllnessRecord]:
    """Every judgement in the seed, confirmed or not."""
    path = (settings or get_settings()).critical_illness_seed_path
    rows: list[CriticalIllnessRecord] = []
    seen: dict[tuple[str, str], set[str | None]] = {}
    for number, entry in enumerate(load_entries(path, "judgements", _Judgement), start=1):
        fields = entry.model_dump() | {"submission_number": entry.submission_number.upper()}
        try:
            row = CriticalIllnessRecord(**fields)
        except ValueError as exc:
            raise ValueError(f"{path}, entry {number}: {exc}") from exc
        pair = (row.submission_number, row.condition)
        # None stands for "not relevant", which no second entry can sit beside.
        mechanisms = seen.setdefault(pair, set())
        if row.ci_mechanism in mechanisms:
            what = " / ".join([*pair, row.ci_mechanism or "not relevant"])
            raise ValueError(f"{path}: {what} is there twice. Keep one entry.")
        mechanisms.add(row.ci_mechanism)
        if None in mechanisms and len(mechanisms) > 1:
            raise ValueError(f"{path}: {' / '.join(pair)} is both relevant and not relevant.")
        rows.append(row)
    return rows
