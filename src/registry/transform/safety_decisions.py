"""A person's decisions on recall and event links (ADR 0030).

The link rule sends what it cannot settle to `needs_review`. The answer is written by hand
in `config/safety_link_decisions.yaml` and read here. Like the mortality seed, an entry that
nobody could audit raises. So does a missing file: read as empty, it would quietly undo
every decision.
"""

from __future__ import annotations

import datetime as dt
from collections.abc import Mapping
from typing import Annotated, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, ValidationError

from registry.config.settings import Settings, get_settings

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class Decision(BaseModel):
    """One link settled. ``record`` is a recall number or an event's report key."""

    submission_number: str
    record: str
    decision: Literal["accept", "reject"]
    decided_on: dt.date
    reason: str
    source: str


Decisions = Mapping[tuple[str, str], Decision]


class _Entry(BaseModel):
    """One YAML entry: one judgement, over one or more records of a device."""

    model_config = ConfigDict(extra="forbid", coerce_numbers_to_str=True)

    submission_number: Text
    records: list[Text] = Field(min_length=1)
    decision: Literal["accept", "reject"]
    decided_on: dt.date
    reason: Text
    source: Text


def load(settings: Settings | None = None) -> dict[tuple[str, str], Decision]:
    """Every decision, by submission number and record."""
    path = (settings or get_settings()).safety_link_decisions_path
    if not path.exists():
        raise ValueError(f"{path} is missing. With no decisions, it should hold `decisions: []`.")
    raw = yaml.safe_load(path.read_text()) or {}
    found: dict[tuple[str, str], Decision] = {}
    for number, item in enumerate(raw.get("decisions") or [], start=1):
        try:
            entry = _Entry.model_validate(item)
        except ValidationError as exc:
            raise ValueError(f"{path}, entry {number}: {exc}") from exc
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
