"""A person's decisions on recall and event links (ADR 0030).

The link rule sends what it cannot settle to `needs_review`. The answer is written by hand
in `config/safety_link_decisions.yaml` and read here, strictly (`curated_yaml`): a file
wrongly read as empty would quietly undo every decision.
"""

from __future__ import annotations

import datetime as dt
from collections.abc import Mapping
from typing import Literal

from pydantic import BaseModel, Field

from registry.config.settings import Settings, get_settings
from registry.transform.curated_yaml import CuratedEntry, PastDate, Text, load_entries


class Decision(BaseModel):
    """One link settled. ``record`` is a recall number or an event's report key."""

    submission_number: str
    record: str
    decision: Literal["accept", "reject"]
    decided_on: dt.date
    reason: str
    source: str


Decisions = Mapping[tuple[str, str], Decision]


class _Entry(CuratedEntry):
    """One YAML entry: one judgement, over one or more records of a device."""

    submission_number: Text
    records: list[Text] = Field(min_length=1)
    decision: Literal["accept", "reject"]
    decided_on: PastDate
    reason: Text
    source: Text


def load(settings: Settings | None = None) -> dict[tuple[str, str], Decision]:
    """Every decision, by submission number and record."""
    path = (settings or get_settings()).safety_link_decisions_path
    found: dict[tuple[str, str], Decision] = {}
    for entry in load_entries(path, "decisions", _Entry):
        for record in entry.records:
            key = (entry.submission_number.upper(), record.upper())
            if key in found:
                raise ValueError(f"{path}: {key[0]} / {key[1]} is decided twice. Keep one entry.")
            found[key] = Decision(
                submission_number=key[0],
                record=key[1],
                **entry.model_dump(exclude={"submission_number", "records"}),
            )
    return found
