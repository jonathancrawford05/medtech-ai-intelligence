"""Curated studies on patient outcomes for the confirmed devices (ADR 0031).

`config/outcome_evidence.yaml` is written by hand, one entry for each study and product.
Each entry says which of two questions the study answers: whether the score *predicts* an
outcome, or whether *using* the device changes one. The first is never evidence of the second.

Only entries the maintainer has confirmed are counted for the mart. Counts, never a score:
a study with a null or unfavourable result counts exactly like one with a good result.
"""

from __future__ import annotations

import datetime as dt
from collections.abc import Collection, Iterable
from typing import Annotated

from pydantic import Field, StringConstraints, model_validator

from registry.config.settings import Settings, get_settings
from registry.schemas import (
    NONE_RECORDED,
    OUTCOME_DESIGNS,
    OutcomeCheckedAgainst,
    OutcomeDesign,
    OutcomeEvidenceRecord,
    OutcomeQuestion,
    OutcomeReview,
    OutcomeSummary,
    OutcomeVersionMatch,
    spark_schema_for,
)
from registry.transform.curated_yaml import CuratedEntry, PastDate, Text, load_entries

OUTCOMES_TABLE = "silver_outcome_evidence"


class _Entry(CuratedEntry):
    """One YAML entry: one study of one product, over its submission numbers."""

    product: Text
    submission_numbers: list[Text] = Field(min_length=1)
    title: Text
    pmid: Annotated[str, StringConstraints(pattern=r"^\d{1,8}$")] | None = None
    nct: Annotated[str, StringConstraints(pattern=r"^NCT\d{8}$")] | None = None
    year: int = Field(ge=1990)
    question: OutcomeQuestion
    version_match: OutcomeVersionMatch
    version_basis: Text
    design: OutcomeDesign
    design_detail: Text
    sample_size: int = Field(gt=0)
    sample_unit: Text
    outcome: Text
    result: Text
    limits: Text
    interests: Text
    checked_against: OutcomeCheckedAgainst
    review: OutcomeReview
    reviewer: Text | None = None
    reviewed_on: PastDate | None = None

    @model_validator(mode="after")
    def _can_be_found_and_dated(self) -> _Entry:
        if not (self.pmid or self.nct):
            raise ValueError("an entry needs a pmid or an nct")
        if self.year > dt.date.today().year:
            raise ValueError(f"year {self.year} is in the future")
        return self


def load(settings: Settings | None = None) -> list[OutcomeEvidenceRecord]:
    """One row for each study, question and device, confirmed or not."""
    path = (settings or get_settings()).outcome_evidence_path
    rows: list[OutcomeEvidenceRecord] = []
    seen: set[tuple[str, str, str]] = set()
    for number, entry in enumerate(load_entries(path, "studies", _Entry), start=1):
        paper = entry.pmid or entry.nct
        url = (
            f"https://pubmed.ncbi.nlm.nih.gov/{entry.pmid}/"
            if entry.pmid
            else f"https://clinicaltrials.gov/study/{entry.nct}"
        )
        for submission in (s.upper() for s in entry.submission_numbers):
            key = (submission, paper, entry.question)
            if key in seen:
                raise ValueError(f"{path}: {' / '.join(key)} is there twice. Keep one entry.")
            seen.add(key)
            try:
                rows.append(
                    OutcomeEvidenceRecord(
                        submission_number=submission,
                        study_key=entry.nct or f"PMID{entry.pmid}",
                        source_url=url,
                        **entry.model_dump(exclude={"submission_numbers"}),
                    )
                )
            except ValueError as exc:
                raise ValueError(f"{path}, entry {number}: {exc}") from exc
    return rows


def _entries(rows: Iterable[OutcomeEvidenceRecord]) -> set[tuple[str, str, str]]:
    """The file's entries behind the rows: a study, its product and its question."""
    return {(r.pmid or r.nct or "", r.product, r.question) for r in rows}


def review_line(rows: Iterable[OutcomeEvidenceRecord]) -> str:
    """How many entries count, and how many wait for the maintainer."""
    rows = list(rows)
    confirmed = len(_entries(r for r in rows if r.review == "confirmed"))
    waiting = len(_entries(r for r in rows if r.review == "unreviewed"))
    total = confirmed + waiting
    return (
        f"{total} outcome study {'entry' if total == 1 else 'entries'}: "
        f"{confirmed} confirmed, {waiting} waiting for review"
    )


def unmatched(
    rows: Iterable[OutcomeEvidenceRecord], devices: Collection[str]
) -> list[tuple[str, str]]:
    """(device, study) of each entry whose device is not among ``devices``."""
    return sorted(
        {(r.submission_number, r.study_key) for r in rows if r.submission_number not in devices}
    )


def summarise(rows: Iterable[OutcomeEvidenceRecord]) -> list[OutcomeSummary]:
    """Counts for each device with a confirmed entry. Studies are counted, not papers."""
    by_device: dict[str, list[OutcomeEvidenceRecord]] = {}
    for row in rows:
        if row.review == "confirmed":
            by_device.setdefault(row.submission_number, []).append(row)
    summaries = []
    for submission, found in sorted(by_device.items()):
        # A review pools studies that may have entries here, so it is counted apart.
        studies = [r for r in found if r.design != "systematic_review"]
        use = [r for r in studies if r.question == "use_changes_outcome"]
        summaries.append(
            OutcomeSummary(
                submission_number=submission,
                outcome_evidence="recorded",
                outcome_studies_predicts=len(
                    {r.study_key for r in studies if r.question == "predicts_outcome"}
                ),
                outcome_studies_use_changes=len({r.study_key for r in use}),
                outcome_use_strongest_design=min(
                    (r.design for r in use), key=OUTCOME_DESIGNS.index, default=NONE_RECORDED
                ),
                outcome_reviews=len({r.study_key for r in found if r not in studies}),
            )
        )
    return summaries


def write(spark, rows: list[OutcomeEvidenceRecord], settings: Settings | None = None) -> None:
    """Overwrite ``silver_outcome_evidence``: derived state, rebuilt from the file."""
    from registry import tables

    frame = spark.createDataFrame(
        [r.model_dump() for r in rows], schema=spark_schema_for(OutcomeEvidenceRecord)
    )
    tables.write_table(
        frame, settings or get_settings(), OUTCOMES_TABLE, mode="overwrite", merge_schema=True
    )


def read(spark, settings: Settings) -> list[OutcomeEvidenceRecord]:
    """The stored rows, or none when the table has not been built."""
    from registry import tables

    if not tables.table_exists(spark, settings, OUTCOMES_TABLE):
        return []
    return [
        OutcomeEvidenceRecord(**row.asDict())
        for row in tables.read_table(spark, settings, OUTCOMES_TABLE).collect()
    ]
