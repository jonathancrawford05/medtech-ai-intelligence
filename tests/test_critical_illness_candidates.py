"""The critical illness candidates report (ADR 0033).

The statements are real: `silver_intended_use` rows for 40 devices, as they stood on
2027-01-02. `HAND_PICKED` was chosen by product name, before any search term was written.
"""

from __future__ import annotations

import csv
import datetime as dt
import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from registry import cli
from registry.config.settings import Settings
from registry.mart import critical_illness_candidates as cc
from registry.schemas import CI_CONDITIONS, CriticalIllnessRecord

HAND_PICKED = {
    "cancer": [
        "K181704",  # Transpara
        "K211678",  # Lunit INSIGHT MMG
        "K213686",  # SKOUT
        "K211951",  # GI Genius
        "K161201",  # ClearRead CT
        "K202300",  # Optellum Virtual Nodule Clinic
        "K241770",  # Prostate MR AI
        "K241232",  # Galen Second Read
        "K221624",  # Avenda Health AI Prostate Cancer Planning
        "K190442",  # Koios DS for Breast
        "K203517",  # Saige-Q
        "K183285",  # cmTriage
        "K260714",  # MammoScreen
    ],
    "stroke": [
        "K193658",  # Viz ICH
        "K223042",  # Viz LVO
        "K200941",  # Rapid LVO
        "K200760",  # Rapid ASPECTS
        "K182130",  # iSchemaView RAPID
        "K180161",  # Viz CTP
    ],
    "coronary_bypass": [
        "K213857",  # HeartFlow Analysis
        "K190868",  # Cleerly Labs
        "K231335",  # Cleerly ISCHEMIA
        "K192442",  # FFRangio
        "K242240",  # CaRi-Plaque
    ],
    "heart_valve": [
        "K241245",  # EchoSolv AS
        "K243229",  # Bunkerhill AVC
        "K261535",  # Hi-D Imaging 4TAVR
        "K254297",  # Tempus ECG-MR
    ],
    "aorta": [
        "K223443",  # Viz AAA
        "K213353",  # Aorta-CAD
        "K222329",  # BriefCase, aortic dissection
        "K251987",  # Rapid Aortic Measurements
    ],
}
PAIRS = [(c, s) for c, found in HAND_PICKED.items() for s in found]


STATEMENTS = Path(__file__).parent / "fixtures" / "critical_illness_statements.json"


@pytest.fixture(scope="module")
def rows():
    found = json.loads(STATEMENTS.read_text(encoding="utf-8"))
    return [r | {"decision_date": dt.date.fromisoformat(r["decision_date"][:10])} for r in found]


@pytest.fixture(scope="module")
def report(rows):
    return cc.search(rows, judged=[])


def _device(text, code="QIH", number="K1", **changes):
    return {
        "submission_number": number,
        "device_name": "D",
        "applicant_resolved": None,
        "decision_date": dt.date(2026, 1, 1),
        "product_code": code,
        "intended_use_text": text,
        "intended_use_pages": [5],
        "source_url": "https://example.org/K1.pdf",
    } | changes


def _pairs(report):
    return {(c.condition, c.submission_number) for c in report.candidates}


class TestSearch:
    @pytest.mark.parametrize(("condition", "submission"), PAIRS)
    def test_finds_every_hand_picked_device(self, report, condition, submission):
        assert (condition, submission) in _pairs(report)

    def test_shows_the_sentence_that_matched(self, report, rows):
        text = {r["submission_number"]: r["intended_use_text"] for r in rows}
        by_terms = [c for c in report.candidates if c.terms]
        assert by_terms
        for c in by_terms:
            assert c.sentence in " ".join(text[c.submission_number].split())
            assert c.terms[0] in c.sentence.lower()

    def test_a_code_is_enough_without_a_statement(self, report):
        (found,) = [c for c in report.candidates if c.submission_number == "DEN200055"]
        assert (found.condition, found.matched_by) == ("cancer", "product_code")
        assert (found.terms, found.sentence) == ([], None)

    def test_a_device_with_nothing_to_search_is_listed_not_dropped(self, report):
        """DermaSensor looks for skin cancer. Its De Novo has no Summary to read."""
        assert [d["submission_number"] for d in report.no_statement] == ["DEN230008"]
        assert "DEN230008" not in {c.submission_number for c in report.candidates}

    def test_a_term_only_ruled_out_is_set_apart(self, report):
        """An X-ray system "not intended for mammography" finds no cancer."""
        assert ("cancer", "K251167") in report.ruled_out
        assert ("cancer", "K251167") not in _pairs(report)

    def test_a_term_ruled_out_once_and_used_once_is_a_candidate(self):
        text = "It is not intended for staging cancer. It detects suspected breast cancer."
        (found,) = cc.search([_device(text)], judged=[]).candidates
        assert found.sentence == "It detects suspected breast cancer."

    def test_an_abbreviation_does_not_end_a_sentence(self):
        text = "It is not intended for patients with other findings, e.g. tumors or cysts."
        report = cc.search([_device(text)], judged=[])
        assert (report.candidates, report.ruled_out) == ([], [("cancer", "K1")])

    def test_treatment_planning_is_set_aside_and_counted(self, report):
        assert ("cancer", "K253091") in report.set_aside
        assert ("cancer", "K253091") not in _pairs(report)

    def test_stroke_volume_is_not_a_stroke(self):
        assert cc.search([_device("Measures stroke volume.")], judged=[]).candidates == []

    def test_a_left_atrial_device_is_not_a_valve(self, report):
        assert ("heart_valve", "K250635") not in _pairs(report)

    def test_product_codes_come_first_then_the_newest(self):
        rows = [
            _device("Finds cancer.", number="K1", decision_date=dt.date(2026, 6, 1)),
            _device("Finds cancer.", number="K2", decision_date=dt.date(2026, 7, 1)),
            _device("Finds cancer.", number="K3", code="QDQ", decision_date=dt.date(2020, 1, 1)),
        ]
        found = cc.search(rows, judged=[]).candidates
        assert [c.submission_number for c in found] == ["K3", "K2", "K1"]
        assert [c.matched_by for c in found] == ["product_code", "terms", "terms"]

    def test_one_device_can_match_several_conditions(self, report):
        assert {("heart_valve", "K250652"), ("heart_attack", "K250652")} <= _pairs(report)

    def test_a_judged_pair_is_left_out_and_counted(self, rows):
        """A draft counts as judged: it waits for the maintainer, not for a search."""
        judgement = CriticalIllnessRecord(
            submission_number="K250652",
            condition="heart_attack",
            relevant=False,
            evidence_quote="q",
            source_url="https://example.org",
            notes="Names it only as a patient group.",
            review="unreviewed",
        )
        found = cc.search(rows, judged=[judgement])
        assert ("heart_attack", "K250652") not in _pairs(found)
        assert ("heart_valve", "K250652") in _pairs(found)
        assert found.judged == 1

    def test_every_condition_has_terms(self):
        assert set(cc.TERMS) == set(CI_CONDITIONS)


def test_csv_has_every_candidate(report, tmp_path):
    cc.write_csv(report.candidates, tmp_path / "c.csv")
    written = list(csv.DictReader((tmp_path / "c.csv").open(encoding="utf-8")))
    assert len(written) == len(report.candidates)
    assert written[0]["condition"] == report.candidates[0].condition


@pytest.mark.spark
class TestCommand:
    def _run(self, monkeypatch, settings, *args):
        monkeypatch.setattr(cli, "get_settings", lambda: settings)
        return CliRunner().invoke(cli.app, ["ci-candidates", *args])

    def _store(self, spark, lakehouse, rows):
        from registry import tables

        devices = [
            (r["submission_number"], r["device_name"], None, r["decision_date"], r["product_code"])
            for r in rows
        ]
        tables.write_table(
            spark.createDataFrame(
                devices,
                "submission_number string, device_name string, applicant_resolved string, "
                "decision_date date, product_code string",
            ),
            lakehouse,
            "silver_devices",
            mode="overwrite",
        )
        tables.write_table(
            spark.createDataFrame(
                [
                    (r["submission_number"], r["intended_use_text"], r["intended_use_pages"], "u")
                    for r in rows
                    if r["intended_use_text"]
                ],
                "submission_number string, intended_use_text string, "
                "intended_use_pages array<int>, source_url string",
            ),
            lakehouse,
            "silver_intended_use",
            mode="overwrite",
        )

    def test_a_missing_table_says_what_to_run(self, spark, lakehouse, monkeypatch):
        result = self._run(monkeypatch, lakehouse)
        assert result.exit_code == 1
        assert "build-silver" in result.output

    def test_prints_one_condition_with_its_definitions(self, spark, lakehouse, monkeypatch, rows):
        self._store(spark, lakehouse, rows)
        result = self._run(monkeypatch, lakehouse, "--condition", "stroke")
        assert result.exit_code == 0, result.output
        assert "K223042" in result.output
        assert "K181704" not in result.output
        definition = Settings().critical_illness_definitions_path.read_text()
        assert "more than 30 days" in definition
        assert "more than 30 days" in result.output
        assert "Not judged" in result.output

    def test_an_unknown_condition_is_refused(self, spark, lakehouse, monkeypatch, rows):
        self._store(spark, lakehouse, rows)
        result = self._run(monkeypatch, lakehouse, "--condition", "gout")
        assert result.exit_code == 1
        assert "heart_attack" in result.output
