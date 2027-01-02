"""Devices to read for the critical illness list (ADR 0033): candidates, never judgements.

For each condition, a device is a candidate when its product code says so, or when its FDA
intended-use statement uses one of the condition's terms. Each comes with the sentence that
matched, so a person can judge it. Nothing here writes a table or the seed.

What the search leaves out is counted or listed, so that a gap never reads as "not relevant":
devices set aside by product code, terms used only to rule something out, pairs already
judged, and devices with no statement to search.
"""

from __future__ import annotations

import csv
import datetime as dt
import re
from collections.abc import Iterable, Mapping
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from registry.config.settings import Settings, get_settings
from registry.schemas import CI_CONDITIONS, CriticalIllnessRecord
from registry.transform import critical_illness, intended_use

# Codes whose every device bears on the condition. Mixed codes, such as `QAS` (triage of any
# urgent finding), are left to the terms.
CODES: dict[str, frozenset[str]] = {
    "cancer": frozenset({"QDQ", "QNP", "OEB", "SHW", "QPN", "PZM"}),
    "coronary_bypass": frozenset({"PJA", "QXZ", "QEK", "QHA"}),
}

# Devices that treat, or image in general, and name a disease only as their setting.
SET_ASIDE: dict[str, str] = {
    "MUJ": "radiotherapy planning",
    "QKB": "radiotherapy contouring",
    "IYE": "radiotherapy machine",
    "HAW": "surgical navigation",
    "KPS": "PET scanner",
    "OUO": "PET and MRI scanner",
    "LNH": "MRI scanner",
}


def _terms(pattern: str) -> re.Pattern[str]:
    return re.compile(rf"\b(?:{pattern})", re.IGNORECASE)


TERMS: dict[str, re.Pattern[str]] = {
    "cancer": _terms(
        r"cancer\w*|carcinoma\w*|malignan\w*|tumou?rs?\b|neoplas\w*|melanoma\w*|metasta\w*"
        r"|lymphoma\w*|lesions? suspicious|suspicious (?:\w+ )?lesions?"
        r"|(?:lung|pulmonary|thyroid) nodul\w*|polyps?\b|adenoma\w*|mammogra\w*"
    ),
    "heart_attack": _terms(
        r"myocardial infarct\w*|acute coronary|heart attacks?|n?stemi\b|occlusion mi\b"
        r"|st[- ]segment|st elevation|myocardial isch\w+|acute mi\b"
    ),
    "stroke": _terms(
        r"strokes?\b(?! volume)|large vessel occlusions?|lvo\b|intracranial (?:h\w+|bleed\w*)"
        r"|cerebral infarct\w*|isch\w+ (?:core|lesions?|brain)|subdural|subarachnoid"
        r"|brain h\w*rrhage|(?:cerebral|intracranial) aneurysms?"
        r"|(?:brain|cerebral) perfusion|perfusion scans of the brain"
    ),
    "coronary_bypass": _terms(
        r"coronary (?:artery |arteries )?(?:stenos\w+|disease|plaques?|calci\w+|obstruct\w+)"
        r"|(?:stenos\w+|plaques?|calci\w+|lesions?) (?:\w+ ){0,3}coronary"
        r"|fractional flow|ffr\w*"
    ),
    "heart_valve": _terms(
        r"(?:aortic|mitral|tricuspid) (?:valve )?(?:stenosis|regurg\w+|calci\w+)"
        r"|valv\w+ (?:heart )?(?:disease|pathology)|heart valves?\b"
        r"|transcatheter (?:aortic|mitral|tricuspid|heart)|tav[ri]\b"
    ),
    "aorta": _terms(
        r"aorta\b|aortic (?:\w+ )?(?:aneurysms?|dissections?|measurements?|syndromes?)"
    ),
}

# A sentence like "not intended for mammography" uses a term only to rule it out.
_RULES_OUT = re.compile(
    r"\bnot (?:been validated|designed|for|indicated|intended|meant|to be used|validated)\b"
    r"|\bexclud(?:es|ing)\b|\bexception of\b|\bwithout pathologies\b",
    re.IGNORECASE,
)
_SENTENCE_END = re.compile(r"(?<=[.!?])(?<!\be\.g\.)(?<!\bi\.e\.)\s+")


@dataclass(frozen=True)
class Candidate:
    condition: str
    submission_number: str
    device_name: str
    company: str | None
    decision_date: dt.date | None
    product_code: str | None
    matched_by: str  # "product_code" | "terms"
    terms: list[str]
    sentence: str | None  # the first that uses a term; None for a code with no term
    pages: list[int]
    source_url: str | None


Pair = tuple[str, str]  # condition, submission number


@dataclass
class Report:
    candidates: list[Candidate] = field(default_factory=list)
    set_aside: list[Pair] = field(default_factory=list)
    ruled_out: list[Pair] = field(default_factory=list)
    no_statement: list[Mapping[str, Any]] = field(default_factory=list)
    judged: int = 0  # pairs of a device and a condition left out


def _match(text: str, pattern: re.Pattern[str]) -> tuple[list[str], str | None, bool]:
    """The terms used, the first sentence using one, and whether all only rule it out."""
    hits = [s for s in _SENTENCE_END.split(text) if pattern.search(s)]
    used = [s for s in hits if not _RULES_OUT.search(s)]
    if not used:
        return [], None, bool(hits)
    terms = (m.group(0).lower() for s in used for m in pattern.finditer(s))
    return list(dict.fromkeys(terms)), used[0], False


def search(
    devices: Iterable[Mapping[str, Any]], *, judged: Iterable[CriticalIllnessRecord]
) -> Report:
    """Every candidate, by condition: product code matches first, then the newest decision."""
    done = {(j.condition, j.submission_number) for j in judged}
    report = Report(judged=len(done))
    for device in devices:
        number, code = device["submission_number"], device["product_code"]
        text = " ".join((device["intended_use_text"] or "").split())
        by_code = [c for c in CI_CONDITIONS if code in CODES.get(c, ())]
        if not text and not by_code:
            report.no_statement.append(device)
        for condition in CI_CONDITIONS:
            pair = (condition, number)
            terms, sentence, only_ruled_out = _match(text, TERMS[condition])
            coded = condition in by_code
            if pair in done or not (terms or coded or only_ruled_out):
                continue
            if code in SET_ASIDE:
                report.set_aside.append(pair)
            elif only_ruled_out and not coded:
                report.ruled_out.append(pair)
            else:
                report.candidates.append(
                    Candidate(
                        condition=condition,
                        submission_number=number,
                        device_name=" ".join(device["device_name"].split()),
                        company=device["applicant_resolved"],
                        decision_date=device["decision_date"],
                        product_code=code,
                        matched_by="product_code" if coded else "terms",
                        terms=terms,
                        sentence=sentence,
                        pages=list(device["intended_use_pages"] or []),
                        source_url=device["source_url"],
                    )
                )
    report.candidates.sort(
        key=lambda c: (c.decision_date or dt.date.min, c.submission_number), reverse=True
    )
    report.candidates.sort(
        key=lambda c: (CI_CONDITIONS.index(c.condition), c.matched_by != "product_code")
    )
    return report


def build(spark, settings: Settings | None = None) -> Report:
    """Read silver, the intended-use pass and the seed. Entry point for the CLI."""
    from registry import tables

    settings = settings or get_settings()
    for table, command in (
        ("silver_devices", "build-silver"),
        (intended_use.INTENDED_USE_TABLE, "extract-intended-use"),
    ):
        if not tables.table_exists(spark, settings, table):
            raise ValueError(f"No {table} table. Run: uv run registry {command}")
    statements = intended_use.rows_by_submission(spark, settings)
    blank = {"intended_use_text": None, "intended_use_pages": None, "source_url": None}
    devices = []
    for row in (
        tables.read_table(spark, settings, "silver_devices")
        .select(
            "submission_number",
            "device_name",
            "applicant_resolved",
            "decision_date",
            "product_code",
        )
        .collect()
    ):
        found = statements.get(row["submission_number"], blank)
        devices.append(row.asDict() | {key: found[key] for key in blank})
    return search(devices, judged=critical_illness.load(settings))


CSV_COLUMNS = list(Candidate.__dataclass_fields__)


def write_csv(rows: list[Candidate], path: Path) -> None:
    """The candidates as a sheet a curator can work through; lists joined with `;`."""
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=CSV_COLUMNS)
        writer.writeheader()
        for row in rows:
            writer.writerow(
                asdict(row)
                | {"terms": "; ".join(row.terms), "pages": "; ".join(map(str, row.pages))}
            )
