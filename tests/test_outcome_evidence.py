"""Curated studies on whether a device's use changes, or its score predicts, outcomes (ADR 0031)."""

from __future__ import annotations

import datetime as dt

import pytest
import yaml
from typer.testing import CliRunner

from registry import cli, lakehouse_report, tables
from registry.config.settings import Settings
from registry.mart import mortality_relevant
from registry.schemas import (
    DeviceRecord,
    EvidenceRecord,
    OutcomeEvidenceRecord,
    spark_schema_for,
)
from registry.transform import mortality_seed
from registry.transform import outcome_evidence as outcomes

ENTRY = """
  - product: Hypotension Prediction Index
    submission_numbers: [K183646]
    title: A randomised trial
    pmid: 39746186
    year: 2025
    question: use_changes_outcome
    version_match: not_stated
    version_basis: The abstract names no version.
    design: randomised_trial
    design_detail: 28 hospitals, intention to treat
    sample_size: 917
    sample_unit: patients
    outcome: Moderate-to-severe acute kidney injury within 7 days
    result: 6.1% vs 7.0%; risk ratio 0.89 (95% CI 0.54 to 1.49)
    limits: Abstract only.
    interests: Not stated in the abstract.
    checked_against: abstract
    review: unreviewed
"""
CONFIRMED = ENTRY.replace(
    "review: unreviewed", "review: confirmed\n    reviewer: J. Doe\n    reviewed_on: 2027-01-01"
)


def _settings(tmp_path, body: str, **kwargs) -> Settings:
    (tmp_path / "outcome_evidence.yaml").write_text(f"version: 1\nstudies:{body}")
    return Settings(config_dir=tmp_path, **kwargs)


def _record(submission="K1", study="1", **changes) -> OutcomeEvidenceRecord:
    fields = {
        "submission_number": submission,
        "study_key": f"PMID{study}",
        "product": "P",
        "title": "T",
        "pmid": study,
        "source_url": "https://example.org",
        "year": 2025,
        "question": "use_changes_outcome",
        "version_match": "same",
        "version_basis": "b",
        "design": "before_after",
        "design_detail": "d",
        "sample_size": 10,
        "sample_unit": "patients",
        "outcome": "o",
        "result": "r",
        "limits": "l",
        "interests": "i",
        "checked_against": "full_text",
        "review": "confirmed",
        "reviewer": "J. Doe",
        "reviewed_on": dt.date(2027, 1, 1),
    }
    return OutcomeEvidenceRecord(**fields | changes)


class TestLoad:
    def test_one_row_for_each_device_of_a_study(self, tmp_path):
        body = ENTRY.replace("[K183646]", "[k183646, K172959]")
        rows = outcomes.load(_settings(tmp_path, body))
        assert [r.submission_number for r in rows] == ["K183646", "K172959"]
        assert {r.study_key for r in rows} == {"PMID39746186"}
        assert rows[0].source_url == "https://pubmed.ncbi.nlm.nih.gov/39746186/"

    def test_a_registered_trial_is_known_by_its_registration(self, tmp_path):
        """Two papers on one trial are one study."""
        body = ENTRY.replace("    year", "    nct: NCT03702244\n    year")
        assert outcomes.load(_settings(tmp_path, body))[0].study_key == "NCT03702244"

    def test_no_studies_yet_is_fine(self, tmp_path):
        assert outcomes.load(_settings(tmp_path, " []")) == []

    @pytest.mark.parametrize(
        "field",
        [
            "submission_numbers",
            "product",
            "title",
            "year",
            "question",
            "version_match",
            "version_basis",
            "design",
            "design_detail",
            "sample_size",
            "sample_unit",
            "outcome",
            "result",
            "limits",
            "interests",
            "checked_against",
            "review",
        ],
    )
    def test_every_field_is_required(self, tmp_path, field):
        (entry,) = yaml.safe_load(ENTRY)
        del entry[field]
        body = "\n" + yaml.safe_dump([entry])
        with pytest.raises(ValueError, match=field):
            outcomes.load(_settings(tmp_path, body))

    @pytest.mark.parametrize(
        ("old", "new", "says"),
        [
            ("use_changes_outcome", "works", "question"),
            ("version_match: not_stated", "version_match: later", "version_match"),
            ("randomised_trial", "trial", "design"),
            ("pmid: 39746186", "doi: 10.1/x", "doi"),
            ("    pmid: 39746186\n", "", "pmid or an nct"),
            ("pmid: 39746186", "pmid: PMC123", "pmid"),
            ("pmid: 39746186", "nct: 03702244", "nct"),
            ("year: 2025", "year: 2999", "future"),
            ("sample_size: 917", "sample_size: 0", "sample_size"),
            ("limits: Abstract only.", "limits: ''", "limits"),
            ("review: unreviewed", "review: confirmed", "reviewer"),
            ("review: unreviewed", "review: unreviewed\n    reviewer: J. Doe", "unreviewed"),
            (
                "review: unreviewed",
                "review: confirmed\n    reviewer: J. Doe\n    reviewed_on: 2999-01-01",
                "future",
            ),
        ],
    )
    def test_an_entry_nobody_can_audit_is_refused(self, tmp_path, old, new, says):
        assert old in ENTRY
        with pytest.raises(ValueError, match="outcome_evidence") as exc:
            outcomes.load(_settings(tmp_path, ENTRY.replace(old, new)))
        assert says in str(exc.value)

    def test_the_same_study_twice_for_a_device_is_refused(self, tmp_path):
        with pytest.raises(ValueError, match="twice"):
            outcomes.load(_settings(tmp_path, ENTRY + ENTRY))

    def test_one_study_can_answer_both_questions(self, tmp_path):
        other = ENTRY.replace("use_changes_outcome", "predicts_outcome")
        assert len(outcomes.load(_settings(tmp_path, ENTRY + other))) == 2

    @pytest.mark.parametrize(
        "body",
        [
            pytest.param(f"study:{ENTRY}", id="mistyped key"),
            pytest.param("version: 1\n", id="no key"),
            pytest.param("", id="empty file"),
            pytest.param("studies:\n", id="key with no value"),
            pytest.param(f"studies:{ENTRY}studies: []\n", id="repeated key"),
            pytest.param(f"studies:{ENTRY}    limits: other\n", id="repeated field"),
            pytest.param("studies: []\nversion: 2\n", id="unknown version"),
        ],
    )
    def test_a_file_that_would_lose_studies_is_refused(self, tmp_path, body):
        (tmp_path / "outcome_evidence.yaml").write_text(body)
        with pytest.raises(ValueError, match="outcome_evidence"):
            outcomes.load(Settings(config_dir=tmp_path))

    def test_a_missing_file_is_an_error(self, tmp_path):
        with pytest.raises(ValueError, match="missing"):
            outcomes.load(Settings(config_dir=tmp_path))


class TestTheRepoFile:
    """The seed: 12 papers, drafted by an agent and reviewed by the maintainer."""

    @pytest.fixture(scope="class")
    def rows(self):
        return outcomes.load(Settings())

    def test_every_device_is_a_confirmed_one(self, rows):
        confirmed = {
            r.submission_number
            for r in mortality_seed.load(Settings())
            if r.mortality_confirmed_flag
        }
        assert outcomes.unmatched(rows, confirmed) == []

    def test_no_epic_study_counts_as_the_cleared_version(self, rows):
        """K260008 is version 2, cleared 2026-09-18; the studies are older."""
        epic = [r for r in rows if r.submission_number == "K260008"]
        assert epic and all(r.version_match != "same" for r in epic)

    def test_the_unread_epic_study_stays_out_of_the_counts(self, rows):
        """Held until its full paper shows whether the score was modified locally (finding 0037)."""
        waiting = {(r.submission_number, r.pmid) for r in rows if r.review == "unreviewed"}
        assert ("K260008", "42932707") in waiting  # other drafts may wait too (ADR 0031)

    def test_the_ecart_trial_says_untreated_patients_improved_too(self, rows):
        (trial,) = [r for r in rows if r.pmid == "35452010"]
        assert trial.version_match == "earlier"
        assert "0.53" in trial.limits and "not subject to the intervention" in trial.limits


class TestSummary:
    def test_counts_by_question_and_names_the_strongest_design(self):
        rows = [
            _record(study="1"),
            _record(study="2", design="randomised_trial"),
            _record(study="3", design="cohort", question="predicts_outcome"),
        ]
        (s,) = outcomes.summarise(rows)
        assert (s.outcome_studies_predicts, s.outcome_studies_use_changes) == (1, 2)
        assert s.outcome_use_strongest_design == "randomised_trial"
        assert s.outcome_evidence == "recorded"

    def test_unreviewed_studies_do_not_count(self):
        draft = {"review": "unreviewed", "reviewer": None, "reviewed_on": None}
        assert outcomes.summarise([_record(**draft)]) == []

    def test_a_review_is_counted_apart(self):
        """It pools studies that may have entries of their own, so adding it would count twice."""
        (s,) = outcomes.summarise([_record(design="systematic_review")])
        assert (s.outcome_reviews, s.outcome_studies_use_changes) == (1, 0)
        assert s.outcome_use_strongest_design == "none recorded"

    def test_two_papers_on_one_trial_are_one_study(self):
        rows = [_record(study=n, study_key="NCT1") for n in ("1", "2")]
        assert outcomes.summarise(rows)[0].outcome_studies_use_changes == 1

    def test_a_prediction_study_gives_no_design_for_changing_outcomes(self):
        (s,) = outcomes.summarise([_record(question="predicts_outcome", design="cohort")])
        assert s.outcome_use_strongest_design == "none recorded"


def _device(submission: str) -> dict:
    return DeviceRecord(
        submission_number=submission,
        device_name=f"Device {submission}",
        applicant_raw="Acme",
        applicant_resolved="Acme",
        decision_date=dt.date(2025, 6, 1),
        pathway="510k",
        specialty_panel="Cardiovascular",
        specialty_category="cardiovascular",
        product_code="QIH",
        device_class="II",
        source_url="https://example.test",
        source_snapshot_id="a",
    ).model_dump()


def _seed(spark, settings, *submissions):
    evidence = [
        EvidenceRecord(
            submission_number=s,
            intended_use_text="Predicts risk of death.",
            intended_use_source="https://example.test",
            mortality_keyword_flag=True,
            mortality_confirmed_flag=True,
            mortality_review_method="human",
            mortality_relevance_type="event_prediction",
        ).model_dump()
        for s in submissions
    ]
    for name, model, rows in (
        ("silver_devices", DeviceRecord, [_device(s) for s in submissions]),
        ("silver_evidence", EvidenceRecord, evidence),
    ):
        frame = spark.createDataFrame(rows, spark_schema_for(model))
        tables.write_table(frame, settings, name, mode="overwrite")


@pytest.mark.spark
class TestMart:
    def test_only_confirmed_studies_reach_the_mart(self, spark, lakehouse):
        draft = {"review": "unreviewed", "reviewer": None, "reviewed_on": None}
        _seed(spark, lakehouse, "K1", "K2")
        outcomes.write(spark, [_record("K1"), _record("K2", **draft)], lakehouse)
        mortality_relevant.run(spark, lakehouse)
        mart = {r["submission_number"]: r for r in mortality_relevant.build(spark, lakehouse)}
        assert mart["K1"]["outcome_evidence"] == "recorded"
        assert mart["K1"]["outcome_use_strongest_design"] == "before_after"
        k2 = mart["K2"]
        assert (k2["outcome_evidence"], k2["outcome_use_strongest_design"]) == (
            "none recorded",
            "none recorded",
        )
        assert (k2["outcome_studies_predicts"], k2["outcome_studies_use_changes"]) == (0, 0)
        assert tables.read_table(spark, lakehouse, outcomes.OUTCOMES_TABLE).count() == 2

    def test_a_mart_without_the_table_says_none_recorded(self, spark, lakehouse):
        _seed(spark, lakehouse, "K1")
        (row,) = mortality_relevant.build(spark, lakehouse)
        assert (row["outcome_evidence"], row["outcome_reviews"]) == ("none recorded", 0)

    def test_inspect_shows_the_same_counts(self, spark, lakehouse):
        draft = {"review": "unreviewed", "reviewer": None, "reviewed_on": None}
        _seed(spark, lakehouse, "K1", "K2")
        rows = [_record("K1"), _record("K1", "2", question="predicts_outcome", design="cohort")]
        outcomes.write(spark, [*rows, _record("K2", "3", **draft)], lakehouse)
        mortality_relevant.run(spark, lakehouse)
        report = lakehouse_report.Report()
        lakehouse_report._outcome_section(report, spark, lakehouse)
        text = "\n".join(report.lines)
        assert "3 outcome study entries: 2 confirmed, 1 waiting for review" in text
        assert "recorded 1 · none recorded 1" in text
        assert "K1  predicts 1 · use changes 1 (strongest: before_after) · reviews 0" in text
        assert "not evidence of no effect" in text
        assert "K2" not in text

    def test_inspect_survives_a_mart_built_before_this(self, spark, lakehouse):
        """The live mart has no such columns until the next build-mart."""
        _seed(spark, lakehouse, "K1")
        old = mortality_relevant.qualifying_frame(spark, lakehouse)
        old = old.drop(*[c for c in old.columns if c.startswith("outcome_")])
        tables.write_table(old, lakehouse, mortality_relevant.MART_TABLE, mode="overwrite")
        report = lakehouse_report.Report()
        lakehouse_report._outcome_section(report, spark, lakehouse)
        assert "build-mart" in "\n".join(report.lines)


@pytest.mark.spark
class TestBuildMart:
    @pytest.fixture
    def invoke(self, monkeypatch, lakehouse, spark, tmp_path):
        def _invoke(body):
            _seed(spark, lakehouse, "K183646")
            settings = _settings(tmp_path, body, lakehouse_root=lakehouse.lakehouse_root)
            (tmp_path / settings.mortality_seed_filename).write_bytes(
                Settings().mortality_seed_path.read_bytes()
            )
            monkeypatch.setattr(cli, "get_settings", lambda: settings)
            return CliRunner().invoke(cli.app, ["build-mart"])

        return _invoke

    def test_reports_what_waits_for_review(self, invoke):
        result = invoke(ENTRY)
        assert result.exit_code == 0, result.output
        assert "1 outcome study entry: 0 confirmed, 1 waiting for review" in result.output
        assert "WARNING" not in result.output

    def test_an_unknown_device_is_reported(self, invoke):
        result = invoke(CONFIRMED.replace("K183646", "K999999"))
        assert result.exit_code == 0, result.output
        assert "K999999 / PMID39746186 matches no device in the mart" in result.output

    def test_the_device_join_is_worked_out_once(self, invoke, spark, monkeypatch):
        """Counted as Spark runs it: each pass over the frame adds its rows again."""
        passes = spark.sparkContext.accumulator(0)
        original = mortality_relevant.qualifying_frame

        def counted(*args):
            frame = original(*args)

            def tally(rows):
                for row in rows:
                    passes.add(1)
                    yield row

            return spark.createDataFrame(frame.rdd.mapPartitions(tally), frame.schema)

        monkeypatch.setattr(mortality_relevant, "qualifying_frame", counted)
        result = invoke(ENTRY)
        assert result.exit_code == 0, result.output
        assert "Wrote 1 row(s)" in result.output
        assert passes.value == 1

    def test_a_bad_file_stops_before_anything_is_written(self, invoke, spark, lakehouse):
        result = invoke(ENTRY.replace("question:", "questoin:"))
        assert result.exit_code == 1
        assert "questoin" in result.output
        assert not tables.table_exists(spark, lakehouse, mortality_relevant.MART_TABLE)
