"""A person's decisions on recall and event links (ADR 0030).

The link rule sends what it cannot settle to `needs_review`. The answer is written by hand
in `config/safety_link_decisions.yaml` and read here. Like the mortality seed, an entry that
nobody could audit raises. So does a file that is missing, or whose `decisions` key is
missing, mistyped or repeated: read as empty, it would quietly undo every decision.
"""

from __future__ import annotations

import datetime as dt
from collections.abc import Mapping
from typing import Annotated, Any, Literal

import yaml
from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    ValidationError,
)

from registry.config.settings import Settings, get_settings

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


def _not_future(value: dt.date) -> dt.date:
    if value > dt.date.today():
        raise ValueError(f"{value} is in the future")
    return value


PastDate = Annotated[dt.date, AfterValidator(_not_future)]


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
    decided_on: PastDate
    reason: Text
    source: Text


class _File(BaseModel):
    """The whole file. ``decisions`` is required, so no typing slip reads as "none"."""

    model_config = ConfigDict(extra="forbid")

    version: Literal[1] = 1
    decisions: list[Any]


class _NoRepeatedKeys(yaml.SafeLoader):
    """YAML keeps the last of two equal keys. Here that would lose a decision."""

    def construct_mapping(self, node: yaml.MappingNode, deep: bool = False) -> dict[Any, Any]:
        seen = set()
        for key, _ in node.value:
            if not isinstance(key, yaml.ScalarNode):
                continue
            if key.value in seen:
                raise yaml.constructor.ConstructorError(
                    None, None, f"the key `{key.value}` is there twice", key.start_mark
                )
            seen.add(key.value)
        return super().construct_mapping(node, deep=deep)


def load(settings: Settings | None = None) -> dict[tuple[str, str], Decision]:
    """Every decision, by submission number and record."""
    path = (settings or get_settings()).safety_link_decisions_path
    if not path.exists():
        raise ValueError(f"{path} is missing. With no decisions, it should hold `decisions: []`.")
    try:
        # A safe loader: _NoRepeatedKeys only adds a check to yaml.SafeLoader.
        file = _File.model_validate(yaml.load(path.read_text(), Loader=_NoRepeatedKeys))
    except (yaml.YAMLError, ValidationError) as exc:
        raise ValueError(f"{path}: {exc}") from exc
    found: dict[tuple[str, str], Decision] = {}
    for number, item in enumerate(file.decisions, start=1):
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
