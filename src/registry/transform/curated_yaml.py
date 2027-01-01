"""Read a hand-curated YAML file strictly (ADR 0031).

In these files a typing slip must never read as "nothing recorded": that would quietly undo
a person's judgements. So a missing file, a missing, unknown or repeated key, and an entry
that fails its model all raise a ``ValueError`` that names the file.
"""

from __future__ import annotations

import datetime as dt
from pathlib import Path
from typing import Annotated, Any, Literal, TypeVar

import yaml
from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    StringConstraints,
    ValidationError,
    create_model,
)

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


def _not_future(value: dt.date) -> dt.date:
    if value > dt.date.today():
        raise ValueError(f"{value} is in the future")
    return value


PastDate = Annotated[dt.date, AfterValidator(_not_future)]


class CuratedEntry(BaseModel):
    """One entry. Unknown fields are refused, and a bare number may stand for text."""

    model_config = ConfigDict(extra="forbid", coerce_numbers_to_str=True)


EntryT = TypeVar("EntryT", bound=CuratedEntry)


class _NoRepeatedKeys(yaml.SafeLoader):
    """YAML keeps the last of two equal keys. Here that would lose a judgement."""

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


def load_entries(path: Path, key: str, model: type[EntryT]) -> list[EntryT]:
    """The entries under the top-level ``key``, each validated by ``model``."""
    if not path.exists():
        raise ValueError(f"{path} is missing. With no entries, it should hold `{key}: []`.")
    file_model = create_model(
        "CuratedFile",
        __config__=ConfigDict(extra="forbid"),
        version=(Literal[1], 1),
        **{key: (list[Any], ...)},
    )
    try:
        # A safe loader: _NoRepeatedKeys only adds a check to yaml.SafeLoader.
        file = file_model.model_validate(yaml.load(path.read_text(), Loader=_NoRepeatedKeys))
    except (yaml.YAMLError, ValidationError) as exc:
        raise ValueError(f"{path}: {exc}") from exc
    entries = []
    for number, item in enumerate(getattr(file, key), start=1):
        try:
            entries.append(model.model_validate(item))
        except ValidationError as exc:
            raise ValueError(f"{path}, entry {number}: {exc}") from exc
    return entries
