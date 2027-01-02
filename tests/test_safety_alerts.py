"""New recalls and adverse events on the mart's devices, recorded once (ADR 0032)."""

from __future__ import annotations

import copy
import datetime as dt
import json

import pytest
from pydantic import ValidationError

from registry.config.settings import Settings
from registry.ingest import openfda_safety as ingest
from registry.mart import safety_alerts as alerts
from registry.schemas import SafetyAlertRecord
from registry.transform import safety_decisions as decisions
from registry.transform import safety_links as links

WEEK1 = dt.datetime(2026, 12, 31, 12, 0)
WEEK2 = WEEK1 + dt.timedelta(days=7)
WEEK3 = WEEK1 + dt.timedelta(days=14)

HEARTFLOW = links.Device(
    "K213857", "HeartFlow Analysis", ("HeartFlow, Inc.",), "PJA", dt.date(2022, 10, 14)
)
AI_RAD = links.Device(
    "K183268",
    "AI-Rad Companion (Cardiovascular)",
    ("Siemens Medical Solutions USA, Inc.",),
    "JAK",
    dt.date(2019, 9, 10),
)
# Z-0659-2027 lists this number; its class was not yet published when it was captured.
RECALLED = "Z-0659-2027"


@pytest.fixture
def bodies(fixtures_dir):
    def rows(name):
        return json.loads((fixtures_dir / "openfda" / name).read_text())["results"]

    return {
        "recall": rows("openfda_recall_bulk.json"),
        "enforcement": rows("openfda_enforcement_bulk.json"),
        "K213857": rows("openfda_event_K213857.json"),
        "K183268": rows("openfda_event_K183268.json"),
    }


@pytest.fixture
def recalled(bodies) -> links.Device:
    """A device the unclassed recall is accepted for."""
    (record,) = [r for r in bodies["recall"] if r["product_res_number"] == RECALLED]
    number = ingest.listed_numbers(record)[0].raw
    return links.Device(
        number, "Recalled", (record["recalling_firm"],), record["product_code"], dt.date(2020, 1, 1)
    )


def _pull(source, submissions, records, at):
    return ingest.pull_record(
        source=source,
        query="q",
        submissions=submissions,
        total=len(records),
        records=copy.deepcopy(records),
        last_updated=at.date(),
        now=at,
    )


def _week(devices, at, *, recalls=(), enforcement=(), events=None):
    numbers = [d.submission_number for d in devices]
    return [
        _pull("recall", numbers, list(recalls), at),
        _pull("enforcement", [], list(enforcement), at),
        *(_pull("event", [n], rows, at) for n, rows in (events or {}).items()),
    ]


def _alerts(pulls, devices, recorded=(), *, at, made=None):
    built = links.build(
        pulls, devices, links.load_company_lookup(Settings()), now=at, decisions=made or {}
    )
    mart = {d.submission_number: (d.device_name, d.makers[0]) for d in devices}
    return alerts.build(built.recalls, built.events, pulls, mart, recorded, now=at)


def _by_change(rows):
    return {(r.record, r.change) for r in rows}


class TestBuild:
    def test_what_the_first_check_found_is_the_baseline(self, bodies):
        pulls = _week([HEARTFLOW], WEEK1, events={"K213857": bodies["K213857"]})
        rows = _alerts(pulls, [HEARTFLOW], at=WEEK1)
        assert len(rows) == 37
        assert {r.change for r in rows} == {"baseline"}

    def test_a_report_first_seen_later_is_new(self, bodies):
        reports = bodies["K213857"]
        week1 = _week([HEARTFLOW], WEEK1, events={"K213857": reports[:36]})
        first = _alerts(week1, [HEARTFLOW], at=WEEK1)
        week2 = _week([HEARTFLOW], WEEK2, events={"K213857": reports})
        (row,) = _alerts(week1 + week2, [HEARTFLOW], first, at=WEEK2)
        assert (row.record, row.change) == (reports[36]["mdr_report_key"], "new")
        assert (row.first_seen_at, row.detected_at) == (WEEK2, WEEK2)
        assert (row.kind, row.link_status) == ("event", "accepted")
        assert row.event_type == reports[36]["event_type"]

    def test_a_first_run_after_two_pulls_still_finds_what_came_between(self, bodies):
        reports = bodies["K213857"]
        pulls = _week([HEARTFLOW], WEEK1, events={"K213857": reports[:36]})
        pulls += _week([HEARTFLOW], WEEK2, events={"K213857": reports})
        changes = [r.change for r in _alerts(pulls, [HEARTFLOW], at=WEEK2)]
        assert (changes.count("baseline"), changes.count("new")) == (36, 1)

    def test_a_first_check_that_found_nothing_is_a_baseline_too(self, bodies):
        pulls = _week([HEARTFLOW], WEEK1, events={"K213857": []})
        assert _alerts(pulls, [HEARTFLOW], at=WEEK1) == []
        pulls += _week([HEARTFLOW], WEEK2, events={"K213857": bodies["K213857"][:1]})
        assert [r.change for r in _alerts(pulls, [HEARTFLOW], at=WEEK2)] == ["new"]

    def test_a_newly_confirmed_device_does_not_flood(self, bodies):
        """Its old reports are new to us, not new."""
        pulls = _week([AI_RAD], WEEK1, events={"K183268": []})
        pulls += _week(
            [AI_RAD, HEARTFLOW], WEEK2, events={"K183268": [], "K213857": bodies["K213857"]}
        )
        rows = _alerts(pulls, [AI_RAD, HEARTFLOW], at=WEEK2)
        assert {r.change for r in rows} == {"baseline"}

    def test_running_again_records_nothing(self, bodies):
        pulls = _week([HEARTFLOW], WEEK1, events={"K213857": bodies["K213857"]})
        first = _alerts(pulls, [HEARTFLOW], at=WEEK1)
        assert _alerts(pulls, [HEARTFLOW], first, at=WEEK2) == []

    def test_a_report_withdrawn_and_returned_is_not_recorded_twice(self, bodies):
        reports = bodies["K213857"][:2]
        pulls = _week([HEARTFLOW], WEEK1, events={"K213857": reports})
        recorded = _alerts(pulls, [HEARTFLOW], at=WEEK1)
        pulls += _week([HEARTFLOW], WEEK2, events={"K213857": reports[:1]})
        assert _alerts(pulls, [HEARTFLOW], recorded, at=WEEK2) == []
        pulls += _week([HEARTFLOW], WEEK3, events={"K213857": reports})
        assert _alerts(pulls, [HEARTFLOW], recorded, at=WEEK3) == []

    def test_a_link_waiting_for_review_is_an_alert_that_says_so(self, bodies):
        pulls = _week([AI_RAD], WEEK1, events={"K183268": []})
        pulls += _week([AI_RAD], WEEK2, events={"K183268": bodies["K183268"]})
        rows = _alerts(pulls, [AI_RAD], at=WEEK2)
        assert len(rows) == 3
        assert {(r.change, r.link_status) for r in rows} == {("new", "needs_review")}

    @pytest.mark.parametrize(("decision", "expected"), [("accept", 1), ("reject", 0)])
    def test_a_person_s_answer(self, bodies, decision, expected):
        pulls = _week([AI_RAD], WEEK1, events={"K183268": bodies["K183268"][:1]})
        recorded = _alerts(pulls, [AI_RAD], at=WEEK1)
        key = ("K183268", bodies["K183268"][0]["mdr_report_key"])
        made = {
            key: decisions.Decision(
                submission_number=key[0],
                record=key[1],
                decision=decision,
                decided_on=dt.date(2027, 1, 1),
                reason="why",
                source="https://example.org",
            )
        }
        rows = _alerts(pulls, [AI_RAD], recorded, at=WEEK2, made=made)
        assert [(r.change, r.link_status) for r in rows] == [("link_accepted", "accepted")][
            :expected
        ]
        assert _alerts(pulls, [AI_RAD], recorded + rows, at=WEEK3, made=made) == []
        if decision == "reject":  # rejected before it was ever recorded: still not an alert
            assert _alerts(pulls, [AI_RAD], at=WEEK2, made=made) == []

    def test_a_recall_class_published_later_is_an_alert(self, bodies, recalled):
        recall = [r for r in bodies["recall"] if r["product_res_number"] == RECALLED]
        pulls = _week([recalled], WEEK1)
        pulls += _week([recalled], WEEK2, recalls=recall)
        (first,) = _alerts(pulls, [recalled], at=WEEK2)
        assert (first.change, first.kind, first.recall_class) == ("new", "recall", None)

        classed = [{"recall_number": RECALLED, "classification": "Class I"}]
        pulls += _week([recalled], WEEK3, recalls=recall, enforcement=classed)
        (second,) = _alerts(pulls, [recalled], [first], at=WEEK3)
        assert second.change == "recall_class_changed"
        assert (second.previous_recall_class, second.recall_class) == (None, "I")
        assert _alerts(pulls, [recalled], [first, second], at=WEEK3) == []

    def test_a_class_that_goes_missing_is_not_an_alert(self, bodies, recalled):
        recall = [r for r in bodies["recall"] if r["product_res_number"] == RECALLED]
        classed = [{"recall_number": RECALLED, "classification": "Class II"}]
        pulls = _week([recalled], WEEK1, recalls=recall, enforcement=classed)
        recorded = _alerts(pulls, [recalled], at=WEEK1)
        pulls += _week([recalled], WEEK2, recalls=recall)
        assert _alerts(pulls, [recalled], recorded, at=WEEK2) == []

    def _accepted_while(self, bodies, recalled, *classes):
        """A waiting recall, accepted in the second week, and its class in each week."""
        recall = [r for r in bodies["recall"] if r["product_res_number"] == RECALLED]
        pulls, recorded, weeks = [], [], []
        for number, recall_class in enumerate(classes):
            at = WEEK1 + number * dt.timedelta(days=7)
            classed = [{"recall_number": RECALLED, "classification": f"Class {recall_class}"}]
            pulls += _week(
                [recalled], at, recalls=recall, enforcement=classed if recall_class else []
            )
            built = links.build(pulls, [recalled], links.load_company_lookup(Settings()), now=at)
            status = "accepted" if number else "needs_review"
            rows = alerts.build(
                [r.model_copy(update={"link_status": status}) for r in built.recalls],
                [],
                pulls,
                {recalled.submission_number: (recalled.device_name, None)},
                recorded,
                now=at,
            )
            recorded += rows
            weeks.append(
                [(r.change, r.link_status, r.previous_recall_class, r.recall_class) for r in rows]
            )
        return weeks

    def test_a_link_accepted_as_its_class_changes_records_both(self, bodies, recalled):
        waiting, accepted, after = self._accepted_while(bodies, recalled, "II", "I", "I")
        assert waiting == [("baseline", "needs_review", None, "II")]
        assert accepted == [
            ("link_accepted", "accepted", "II", "I"),
            ("recall_class_changed", "accepted", "II", "I"),
        ]
        assert after == []

    def test_a_class_missing_when_its_link_is_accepted_is_not_forgotten(self, bodies, recalled):
        """The same class coming back is not a change. A different one is, from the last known."""
        _, accepted, same = self._accepted_while(bodies, recalled, "II", None, "II")
        assert accepted == [("link_accepted", "accepted", "II", None)]
        assert same == []
        _, _, different = self._accepted_while(bodies, recalled, "II", None, "I")
        assert different == [("recall_class_changed", "accepted", "II", "I")]

    def test_a_number_added_to_an_old_recall_is_new_for_that_device(self, bodies, recalled):
        (after,) = [r for r in bodies["recall"] if r["product_res_number"] == RECALLED]
        before = {**after, "k_numbers": ["K999999"], "pma_numbers": []}
        pulls = _week([recalled], WEEK1, recalls=[before])
        pulls += _week([recalled], WEEK2, recalls=[after])
        assert _by_change(_alerts(pulls, [recalled], at=WEEK2)) == {(RECALLED, "new")}

    def test_only_the_mart_s_devices(self, bodies):
        pulls = _week([HEARTFLOW], WEEK1, events={"K213857": bodies["K213857"]})
        built = links.build(pulls, [HEARTFLOW], links.load_company_lookup(Settings()), now=WEEK1)
        assert alerts.build(built.recalls, built.events, pulls, {}, [], now=WEEK1) == []


class TestRecord:
    def test_an_unknown_change_is_refused(self, bodies):
        pulls = _week([HEARTFLOW], WEEK1, events={"K213857": bodies["K213857"][:1]})
        (row,) = _alerts(pulls, [HEARTFLOW], at=WEEK1)
        with pytest.raises(ValidationError):
            SafetyAlertRecord(**{**row.model_dump(), "change": "rumour"})

    def test_a_rejected_link_is_refused(self, bodies):
        pulls = _week([HEARTFLOW], WEEK1, events={"K213857": bodies["K213857"][:1]})
        (row,) = _alerts(pulls, [HEARTFLOW], at=WEEK1)
        with pytest.raises(ValidationError):
            SafetyAlertRecord(**{**row.model_dump(), "link_status": "rejected"})


class TestLines:
    def _rows(self, bodies):
        reports = bodies["K213857"]
        pulls = _week([HEARTFLOW], WEEK1, events={"K213857": []})
        pulls += _week([HEARTFLOW], WEEK2, events={"K213857": reports})
        return _alerts(pulls, [HEARTFLOW], at=WEEK2)

    def test_injuries_come_before_malfunctions(self, bodies):
        lines = alerts.alert_lines(self._rows(bodies))
        kinds = ["Injury" in line for line in lines if " event " in line]
        assert len(kinds) == 37
        assert kinds == sorted(kinds, reverse=True)
        assert sum(kinds) == 5

    def test_deaths_and_class_i_recalls_come_first(self, bodies):
        row = self._rows(bodies)[0]
        kinds = [
            ("event", "Malfunction", None),
            ("recall", None, "III"),
            ("event", "Injury", None),
            ("recall", None, "II"),
            ("event", "Death", None),
            ("recall", None, "I"),
        ]
        rows = [
            row.model_copy(
                update={"kind": kind, "record": str(n), "event_type": event, "recall_class": class_}
            )
            for n, (kind, event, class_) in enumerate(kinds)
        ]
        order = [
            int(line.split("\n")[1].split()[1]) for line in alerts.alert_lines(rows) if "\n" in line
        ]
        assert set(order[:2]) == {4, 5}
        assert set(order[2:4]) == {2, 3}
        assert set(order[4:]) == {0, 1}

    def test_says_what_a_report_is_and_is_not(self, bodies):
        assert "allegation" in "\n".join(alerts.alert_lines(self._rows(bodies)))

    def test_nothing_new_is_not_called_safe(self):
        (line,) = alerts.alert_lines([])
        assert "Nothing new" in line
        assert "not evidence" in line


@pytest.mark.spark
class TestRun:
    def _store(self, spark, lakehouse, monkeypatch, pulls, device):
        monkeypatch.setattr(links, "read_devices", lambda *_: [device])
        ingest.append(spark, lakehouse, pulls)
        links.run(spark, lakehouse)

    def _mart(self, spark, lakehouse):
        from registry import tables

        df = spark.createDataFrame(
            [("K213857", "HeartFlow Analysis", "HeartFlow", "HeartFlow, Inc.")],
            "submission_number string, device_name string, applicant_resolved string, "
            "applicant_raw string",
        )
        tables.write_table(df, lakehouse, "gold_mortality_relevant", mode="overwrite")

    def test_appends_once_and_never_rewrites(self, spark, lakehouse, bodies, monkeypatch):
        from registry import tables

        self._mart(spark, lakehouse)
        reports = bodies["K213857"]
        week1 = _week([HEARTFLOW], WEEK1, events={"K213857": reports[:36]})
        self._store(spark, lakehouse, monkeypatch, week1, HEARTFLOW)
        assert len(alerts.run(spark, lakehouse, now=WEEK1)) == 36
        before = {repr(r) for r in tables.read_table(spark, lakehouse, alerts.TABLE).collect()}

        week2 = _week([HEARTFLOW], WEEK2, events={"K213857": reports})
        self._store(spark, lakehouse, monkeypatch, week2, HEARTFLOW)
        assert [r.change for r in alerts.run(spark, lakehouse, now=WEEK2)] == ["new"]
        assert alerts.run(spark, lakehouse, now=WEEK3) == []
        after = {repr(r) for r in tables.read_table(spark, lakehouse, alerts.TABLE).collect()}
        assert before < after
        assert len(after) == 37

    def test_no_alerts_still_makes_the_table(self, spark, lakehouse, monkeypatch):
        from registry import tables

        self._mart(spark, lakehouse)
        pulls = _week([HEARTFLOW], WEEK1, events={"K213857": []})
        self._store(spark, lakehouse, monkeypatch, pulls, HEARTFLOW)
        assert alerts.run(spark, lakehouse, now=WEEK1) == []
        assert tables.read_table(spark, lakehouse, alerts.TABLE).count() == 0

    def test_links_older_than_the_newest_pull_are_refused(
        self, spark, lakehouse, bodies, monkeypatch
    ):
        """Otherwise a skipped build-safety would read as "nothing new"."""
        self._mart(spark, lakehouse)
        week1 = _week([HEARTFLOW], WEEK1, events={"K213857": []})
        self._store(spark, lakehouse, monkeypatch, week1, HEARTFLOW)
        week2 = _week([HEARTFLOW], WEEK2, events={"K213857": bodies["K213857"]})
        ingest.append(spark, lakehouse, week2)
        with pytest.raises(ValueError, match="build-safety"):
            alerts.run(spark, lakehouse, now=WEEK2)

    def test_inspect_shows_the_newest_alerts(self, spark, lakehouse, bodies, monkeypatch):
        from registry import lakehouse_report as report_module

        def section() -> str:
            report = report_module.Report()
            report_module._alerts_section(report, spark, lakehouse)
            assert report.ok
            return "\n".join(report.lines)

        assert "safety-alerts" in section()  # no table yet: says what to run
        self._mart(spark, lakehouse)
        reports = bodies["K213857"]
        pulls = _week([HEARTFLOW], WEEK1, events={"K213857": reports[:36]})
        pulls += _week([HEARTFLOW], WEEK2, events={"K213857": reports})
        self._store(spark, lakehouse, monkeypatch, pulls, HEARTFLOW)
        alerts.run(spark, lakehouse, now=WEEK2)
        text = section()
        assert "1 alert(s) recorded; 36 baseline record(s)" in text
        assert f"event {reports[36]['mdr_report_key']}" in text
        assert reports[0]["mdr_report_key"] not in text

    def test_the_command_fails_loudly(self, spark, lakehouse, monkeypatch):
        from typer.testing import CliRunner

        from registry import cli

        monkeypatch.setattr(cli, "get_settings", lambda: lakehouse)
        result = CliRunner().invoke(cli.app, ["safety-alerts"])
        assert result.exit_code == 1
        assert "build-mart" in result.output

    def test_a_missing_table_says_what_to_run(self, spark, lakehouse):
        with pytest.raises(ValueError, match="build-mart"):
            alerts.run(spark, lakehouse)
        self._mart(spark, lakehouse)
        with pytest.raises(ValueError, match="fetch-safety"):
            alerts.run(spark, lakehouse)
