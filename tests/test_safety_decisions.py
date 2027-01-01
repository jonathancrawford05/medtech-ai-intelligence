"""A person's decisions on recall and event links (ADR 0030), over real captured records."""

from __future__ import annotations

import datetime as dt
import json
from collections import Counter

import pytest
from typer.testing import CliRunner

from registry import cli
from registry.config.settings import Settings
from registry.ingest import openfda_safety as ingest
from registry.lakehouse_report import review_lines, safety_lines
from registry.schemas import DeviceRecallRecord
from registry.transform import safety_decisions as decisions
from registry.transform import safety_links as links

NOW = dt.datetime(2026, 12, 31, 12, 0)
SMARTTARGET = links.Device(
    "K170250", "SmartTarget", ("SmartTarget, Ltd.",), "LLZ", dt.date(2017, 6, 7)
)
AI_RAD = links.Device(
    "K183268",
    "AI-Rad Companion (Cardiovascular)",
    ("Siemens Medical Solutions USA, Inc.",),
    "JAK",
    dt.date(2019, 9, 10),
)
PRISTINA = links.Device(
    "P130020/S005", "Senographe Pristina 3D", ("GE Healthcare",), "OTE", dt.date(2025, 11, 21)
)
COBALT = links.Device(
    "P980016/S939", "Cobalt MRI ICD", ("Medtronic",), "LWS", dt.date(2025, 10, 28)
)
RAPIDSCREEN = links.Device(
    "P000041", "RAPIDSCREEN RS-2000", ("RIVERAIN MEDICAL GROUP",), "MYN", dt.date(2001, 7, 12)
)
HEARTFLOW = links.Device(
    "K213857", "HeartFlow Analysis", ("HeartFlow, Inc.",), "PJA", dt.date(2022, 10, 14)
)
ARTHREX = ["11991234", "14435496", "15758790"]

ENTRY = """
  - submission_number: K170250
    records: [Z-1243-2026]
    decision: accept
    decided_on: 2026-12-31
    reason: FDA registers K170250 under Focalyx, the firm that recalled it.
    source: https://api.fda.gov/device/registrationlisting.json?search=k_number:K170250
"""


def _settings(tmp_path, body: str) -> Settings:
    (tmp_path / "safety_link_decisions.yaml").write_text(f"version: 1\ndecisions:{body}")
    return Settings(config_dir=tmp_path)


def _decide(submission, records, decision):
    return {
        (submission, r): decisions.Decision(
            submission_number=submission,
            record=r,
            decision=decision,
            decided_on=dt.date(2026, 12, 30),
            reason="why",
            source="https://example.org",
        )
        for r in records
    }


def _pull(source, submissions, records):
    return ingest.pull_record(
        source=source,
        query="q",
        submissions=submissions,
        total=len(records),
        records=records,
        last_updated=dt.date(2026, 12, 28),
        now=NOW,
    )


@pytest.fixture
def pulls(fixtures_dir):
    def rows(name):
        return json.loads((fixtures_dir / "openfda" / name).read_text())["results"]

    devices = [d.submission_number for d in (SMARTTARGET, AI_RAD, PRISTINA, HEARTFLOW)]
    recalls = rows("openfda_recall_bulk.json") + rows("openfda_recall_code_only.json")
    return [
        _pull("recall", devices, recalls),
        _pull("enforcement", [], rows("openfda_enforcement_bulk.json")),
        _pull("event", ["K183268"], rows("openfda_event_K183268.json")),
        _pull("event", ["K213857"], rows("openfda_event_K213857.json")),
    ]


def _build(pulls, made=None):
    return links.build(
        pulls,
        [SMARTTARGET, AI_RAD, PRISTINA, HEARTFLOW],
        links.load_company_lookup(Settings()),
        now=NOW,
        decisions=made or {},
    )


def _summary(built, submission):
    return next(s for s in built.summaries if s.submission_number == submission)


class TestLoad:
    def test_the_repo_file_loads(self):
        assert isinstance(decisions.load(Settings()), dict)

    def test_the_recorded_decisions_settle_their_links(self, pulls):
        """The maintainer's first decisions, 2027-01-01 (finding 0035)."""
        built = _build(pulls, decisions.load(Settings()))
        assert _summary(built, "K170250").recalls_status == "linked"
        assert _summary(built, "K183268").events_status == "rejected_only"

    def test_the_pma_decisions_settle_the_captured_links(self, fixtures_dir):
        """The maintainer's decisions on the waiting PMA links, 2027-01-01 (finding 0036)."""
        path = fixtures_dir / "openfda" / "openfda_recall_bulk.json"
        devices = [COBALT, PRISTINA, RAPIDSCREEN]
        pull = _pull(
            "recall",
            [d.submission_number for d in devices],
            json.loads(path.read_text())["results"],
        )
        built = links.build(
            [pull],
            devices,
            links.load_company_lookup(Settings()),
            now=NOW,
            decisions=decisions.load(Settings()),
        )
        rows = {(r.submission_number, r.recall_number): r for r in built.recalls}
        assert {key: r.link_status for key, r in rows.items()} == {
            ("P980016/S939", "Z-2209-2024"): "accepted",  # Cobalt XT DR
            ("P980016/S939", "Z-2128-2025"): "rejected",  # clinic programmer software
            ("P130020/S005", "Z-0328-2027"): "accepted",
            ("P000041", "Z-1174-06"): "rejected",  # RS-Digital
        }
        # Accepted, but still marked as older than S939.
        assert rows["P980016/S939", "Z-2209-2024"].predates_clearance is True
        assert _summary(built, "P000041").recalls_status == "rejected_only"

    def test_every_pma_link_that_waited_has_a_decision(self):
        """120 links on five devices: a lost record changes a count, and a repeat fails to load."""
        made = Counter(
            (d.submission_number, d.decision)
            for d in decisions.load(Settings()).values()
            if d.submission_number.startswith("P")
        )
        assert made == {
            ("P980016/S939", "accept"): 23,
            ("P980016/S939", "reject"): 92,
            ("P220012/S059", "accept"): 1,
            ("P130020/S005", "accept"): 1,
            ("P140011/S008", "reject"): 1,
            ("P000041", "reject"): 2,
        }

    def test_one_entry_can_cover_several_records(self, tmp_path):
        body = ENTRY.replace("[Z-1243-2026]", "[Z-1243-2026, 11991234]")
        got = decisions.load(_settings(tmp_path, body))
        assert set(got) == {("K170250", "Z-1243-2026"), ("K170250", "11991234")}
        assert got["K170250", "11991234"].decided_on == dt.date(2026, 12, 31)

    def test_no_decisions_yet_is_fine(self, tmp_path):
        assert decisions.load(_settings(tmp_path, " []")) == {}

    @pytest.mark.parametrize(
        ("old", "new"),
        [
            ("decision: accept", "decision: maybe"),
            ("reason: FDA", "note: FDA"),
            ("source: https", "link: https"),
            ("decided_on: 2026-12-31", "decided_on: soon"),
            ("records: [Z-1243-2026]", "records: []"),
            ("records: [Z-1243-2026]", "records: Z-1243-2026"),
            ("submission_number: K170250", "submission_number: ''"),
        ],
    )
    def test_an_entry_nobody_can_audit_is_refused(self, tmp_path, old, new):
        assert old in ENTRY
        with pytest.raises(ValueError, match="safety_link_decisions"):
            decisions.load(_settings(tmp_path, ENTRY.replace(old, new)))

    def test_a_decision_dated_in_the_future_is_refused(self, tmp_path):
        later = (dt.date.today() + dt.timedelta(days=2)).isoformat()
        with pytest.raises(ValueError, match="future"):
            decisions.load(_settings(tmp_path, ENTRY.replace("2026-12-31", later)))

    def test_two_decisions_on_one_link_are_refused(self, tmp_path):
        with pytest.raises(ValueError, match="twice"):
            decisions.load(_settings(tmp_path, ENTRY + ENTRY.replace("accept", "reject")))

    def test_a_missing_file_is_an_error(self, tmp_path):
        """Read as empty, it would quietly undo every decision."""
        with pytest.raises(ValueError, match="safety_link_decisions"):
            decisions.load(Settings(config_dir=tmp_path))

    @pytest.mark.parametrize(
        ("body", "says"),
        [
            pytest.param(f"version: 1\ndecision:{ENTRY}", "decision", id="mistyped key"),
            pytest.param(f"decisions: []\ndecisons:{ENTRY}", "decisons", id="unknown key"),
            pytest.param("version: 1\n", "decisions", id="no key"),
            pytest.param("", "decisions", id="empty file"),
            pytest.param("decisions:\n", "decisions", id="key with no value"),
            pytest.param("- decisions\n", "decisions", id="not a mapping"),
            pytest.param(f"decisions:{ENTRY}decisions: []\n", "twice", id="repeated key"),
            pytest.param("decisions: [\n", "safety_link_decisions", id="not YAML"),
        ],
    )
    def test_a_file_that_would_lose_every_decision_is_refused(self, tmp_path, body, says):
        """Each once loaded as no decisions, or failed without naming the file."""
        (tmp_path / "safety_link_decisions.yaml").write_text(body)
        with pytest.raises(ValueError, match="safety_link_decisions") as exc:
            decisions.load(Settings(config_dir=tmp_path))
        assert says in str(exc.value)

    def test_two_entries_run_together_are_refused(self, tmp_path):
        """Without its dash the second entry would replace the first."""
        second = ENTRY.replace("  - ", "    ").replace("K170250", "K183268").lstrip("\n")
        with pytest.raises(ValueError, match="twice"):
            decisions.load(_settings(tmp_path, ENTRY + second))


class TestBuild:
    def test_without_a_decision_the_link_waits(self, pulls):
        s = _summary(_build(pulls), "K170250")
        assert (s.recalls_status, s.recalls, s.recalls_needs_review) == ("needs_review_only", 0, 1)

    def test_an_accepted_link_is_counted_and_says_who_decided(self, pulls):
        built = _build(pulls, _decide("K170250", ["Z-1243-2026"], "accept"))
        (row,) = [r for r in built.recalls if r.submission_number == "K170250"]
        assert (row.link_status, row.link_agrees_on) == ("accepted", ["product_code"])
        assert (row.link_decided_on, row.link_decision_reason) == (dt.date(2026, 12, 30), "why")
        assert row.link_decision_source == "https://example.org"
        s = _summary(built, "K170250")
        assert (s.recalls_status, s.recalls, s.recalls_needs_review) == ("linked", 1, 0)

    def test_a_person_can_accept_what_the_rule_never_does(self, pulls):
        built = _build(pulls, _decide("P130020/S005", ["Z-0328-2027"], "accept"))
        (row,) = [r for r in built.recalls if r.submission_number == "P130020/S005"]
        assert (row.link_method, row.link_status) == ("pma_base", "accepted")

    def test_rejected_links_are_kept_and_counted_apart(self, pulls):
        built = _build(pulls, _decide("K183268", ARTHREX, "reject"))
        rows = [e for e in built.events if e.submission_number == "K183268"]
        assert [e.link_status for e in rows] == ["rejected"] * 3
        s = _summary(built, "K183268")
        assert (s.events, s.events_needs_review, s.events_rejected) == (0, 0, 3)
        # Not "none_found": the search did find reports.
        assert s.events_status == "rejected_only"

    def test_a_link_still_waiting_outranks_a_rejected_one(self, pulls):
        s = _summary(_build(pulls, _decide("K183268", ARTHREX[:1], "reject")), "K183268")
        assert (s.events_status, s.events_needs_review, s.events_rejected) == (
            "needs_review_only",
            2,
            1,
        )

    def test_a_rejection_outlasts_a_rule_that_would_accept(self, pulls):
        key = _build(pulls).events[-1].report_key
        built = _build(pulls, _decide("K213857", [key], "reject"))
        s = _summary(built, "K213857")
        assert (s.events, s.events_rejected) == (36, 1)

    def test_a_decision_that_matches_nothing_is_reported(self, pulls):
        made = _decide("K170250", ["Z-1243-2062"], "accept")  # a mistyped number
        built = _build(pulls, made)
        assert built.unmatched_decisions == [("K170250", "Z-1243-2062")]
        assert _summary(built, "K170250").recalls_status == "needs_review_only"

    def test_the_rule_alone_cannot_accept_without_agreement(self, pulls):
        (row,) = [r for r in _build(pulls).recalls if r.submission_number == "K170250"]
        with pytest.raises(ValueError, match="agreement"):
            DeviceRecallRecord(**{**row.model_dump(), "link_status": "accepted"})
        with pytest.raises(ValueError, match="person"):
            DeviceRecallRecord(**{**row.model_dump(), "link_status": "rejected"})


class TestReport:
    def test_waiting_links_are_listed_with_what_a_decision_needs(self, pulls):
        built = _build(pulls)
        text = "\n".join(review_lines(built.recalls, built.events, limit=2))
        assert "K170250  1 waiting" in text
        assert "Z-1243-2026" in text and "Focalyx Technologies, LLC." in text
        assert "K183268  3 waiting" in text and "... 1 more" in text
        assert "K213857" not in text

    def test_one_device_can_be_listed_in_full(self, pulls):
        built = _build(pulls)
        text = "\n".join(review_lines(built.recalls, built.events, limit=1, device="K183268"))
        assert all(key in text for key in ARTHREX)
        assert "K170250" not in text

    def test_nothing_waiting_says_so(self):
        assert review_lines([], []) == ["No links are waiting for review."]

    def test_rejected_only_is_not_folded_into_none_found(self, pulls):
        built = _build(pulls, _decide("K183268", ARTHREX, "reject"))
        text = "\n".join(safety_lines([s.model_dump() for s in built.summaries], built.recalls))
        assert "rejected only 1" in text


@pytest.mark.spark
class TestTables:
    def test_tables_built_before_decisions_gain_the_columns(
        self, spark, lakehouse, pulls, monkeypatch, tmp_path
    ):
        """The live tables exist already, without the new columns."""
        from registry import tables

        new = ["link_decided_on", "link_decision_reason", "link_decision_source"]
        old = spark.createDataFrame(
            [r.model_dump() for r in _build(pulls).recalls],
            links.schema_of(links.RECALLS_TABLE),
        ).drop(*new)
        tables.write_table(old, lakehouse, links.RECALLS_TABLE, mode="overwrite")
        ingest.append(spark, lakehouse, pulls)
        monkeypatch.setattr(links, "read_devices", lambda *_: [SMARTTARGET])
        monkeypatch.setattr(
            links, "load_decisions", lambda _: _decide("K170250", ["Z-1243-2026"], "accept")
        )
        links.run(spark, lakehouse)
        (row,) = tables.read_table(spark, lakehouse, links.RECALLS_TABLE).collect()
        assert row["link_status"] == "accepted"
        assert row["link_decided_on"] == dt.date(2026, 12, 30)


class TestCommands:
    @pytest.fixture
    def invoke(self, monkeypatch, lakehouse):
        monkeypatch.setattr(cli, "get_settings", lambda: lakehouse)
        return lambda *args: CliRunner().invoke(cli.app, list(args))

    @pytest.mark.spark
    def test_review_safety_without_tables_says_what_to_run(self, invoke, spark):
        result = invoke("review-safety")
        assert result.exit_code == 1
        assert "No safety tables yet. Run: uv run registry build-safety" in result.output

    @pytest.mark.spark
    def test_review_safety_lists_a_waiting_link(self, invoke, spark, lakehouse, pulls):
        from registry import tables

        built = _build(pulls)
        for name, rows in (
            (links.RECALLS_TABLE, built.recalls),
            (links.EVENTS_TABLE, built.events),
        ):
            frame = spark.createDataFrame([r.model_dump() for r in rows], links.schema_of(name))
            tables.write_table(frame, lakehouse, name, mode="overwrite")

        result = invoke("review-safety", "--device", "k170250")
        assert result.exit_code == 0
        assert "K170250  1 waiting" in result.output
        assert "Z-1243-2026" in result.output
        assert "K183268" not in result.output

    def test_build_safety_warns_of_a_decision_that_matches_nothing(
        self, invoke, monkeypatch, pulls
    ):
        import registry.spark_session

        built = _build(pulls, _decide("K170250", ["Z-1243-2062"], "accept"))
        monkeypatch.setattr(registry.spark_session, "get_spark", lambda _: object())
        monkeypatch.setattr(links, "run", lambda *_: built)
        result = invoke("build-safety")
        assert result.exit_code == 0
        assert "the decision on K170250 / Z-1243-2062 matches no link" in result.output
