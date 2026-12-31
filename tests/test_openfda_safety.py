"""Recalls and adverse events from openFDA (ADR 0028, 0029), over real captured records.

Fixtures are trimmed captures of 2026-12-31; see ``tests/fixtures/openfda/PROVENANCE.md``.
"""

from __future__ import annotations

import datetime as dt
import io
import json
import zipfile

import httpx
import pytest
import respx

from registry.config.settings import Settings
from registry.ingest import openfda_safety as ingest
from registry.ingest.openfda_client import OpenFdaClient, OpenFdaError, OpenFdaUnavailableError
from registry.lakehouse_report import safety_lines
from registry.transform import safety_links as links

EVENT = r"https://api\.fda\.gov/device/event\.json"
NOW = dt.datetime(2026, 12, 31, 12, 0)

# The silver rows the fixtures refer to, as the live table holds them.
DEVICES = {
    n: links.Device(n, name, tuple(makers), code, dt.date.fromisoformat(date))
    for n, name, makers, code, date in [
        ("K213857", "HeartFlow Analysis", ["HeartFlow, Inc."], "PJA", "2022-10-14"),
        (
            "K183268",
            "AI-Rad Companion (Cardiovascular)",
            ["Siemens Medical Solutions USA, Inc.", "Siemens Healthineers"],
            "JAK",
            "2019-09-10",
        ),
        ("K183133", "MRCP+ v1.0", ["Perspectum Diagnostics Ltd"], "LLZ", "2019-01-09"),
        (
            "K213642",
            "Voluson S6, Voluson S8, Voluson S8t, Voluson S10, Voluson S10 Expert",
            ["GE Healthcare", "GE HealthCare"],
            "IYN",
            "2022-01-13",
        ),
        ("K222312", "RayStation 12A", ["RaySearch Laboratories AB (publ)"], "MUJ", "2023-03-29"),
        ("K190387", "RayStation", ["RaySearch Laboratories AB (publ)"], "MUJ", "2019-06-19"),
        ("K213583", "Achieva, Ingenia", ["Philips Medical Systems"], "LNH", "2022-05-16"),
        ("K223288", "Cranial Navigation", ["Brainlab AG"], "HAW", "2023-07-21"),
        ("P950009", "AUTOPAP(R) 300 QC", ["BD DIAGNOSTICS"], "NMN", "1995-09-29"),
        ("P000041", "RAPIDSCREEN RS-2000", ["RIVERAIN MEDICAL GROUP"], "MYN", "2001-07-12"),
        ("P130020/S005", "Senographe Pristina 3D", ["GE Healthcare"], "OTE", "2025-11-21"),
        ("P980016/S939", "Cobalt MRI ICD", ["Medtronic"], "LWS", "2025-10-28"),
        ("K250902", "HeartFlow Analysis", ["HeartFlow, Inc."], "PJA", "2025-07-18"),
        ("K161959", "ClearView cCAD", ["ClearView Diagnostics Inc."], "LLZ", "2016-12-28"),
        ("K170250", "SmartTarget", ["SmartTarget, Ltd."], "LLZ", "2017-06-07"),
        (
            "K203448",
            "uCT ATLAS with uWS-CT-Dual Energy Analysis",
            ["Shanghai United Imaging Healthcare Co., Ltd."],
            "JAK",
            "2021-03-12",
        ),
        ("K223830", "Ultrasound System 2300", ["BK Medical Aps"], "IYN", "2023-04-11"),
    ]
}


@pytest.fixture
def openfda_dir(fixtures_dir):
    return fixtures_dir / "openfda"


def _body(openfda_dir, name: str) -> dict:
    return json.loads((openfda_dir / name).read_text())


def _client(**overrides) -> OpenFdaClient:
    return OpenFdaClient(Settings(http_backoff_seconds=0.0, **overrides))


def _serve_pages(body: dict):
    """Answer like the API: at most `limit` rows from `skip`, with the true total."""

    def handler(request: httpx.Request) -> httpx.Response:
        skip = int(request.url.params.get("skip", 0))
        limit = int(request.url.params["limit"])
        rows = body["results"][skip : skip + limit]
        meta = {**body["meta"], "results": {**body["meta"]["results"], "skip": skip}}
        return httpx.Response(200, json={"meta": meta, "results": rows})

    return handler


def _zip(body: dict) -> io.BytesIO:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("data.json", json.dumps(body, indent=2))
    buffer.seek(0)
    return buffer


class TestSearchAll:
    @respx.mock
    def test_reads_every_page_of_a_long_result(self, openfda_dir):
        route = respx.get(url__regex=EVENT).mock(
            side_effect=_serve_pages(_body(openfda_dir, "openfda_event_K213642.json"))
        )
        page = _client().search_all("/device/event.json", "q", key="mdr_report_key")
        assert page.total == 202
        assert len({r["mdr_report_key"] for r in page.results}) == 202
        assert route.call_count == 3
        assert page.last_updated == dt.date(2026, 12, 9)

    @respx.mock
    def test_is_never_answered_from_the_cache(self, openfda_dir, tmp_path):
        route = respx.get(url__regex=EVENT).mock(
            side_effect=_serve_pages(_body(openfda_dir, "openfda_event_K183133.json"))
        )
        client = _client(openfda_cache_dir=str(tmp_path / "cache"))
        for _ in range(2):
            client.search_all("/device/event.json", "q", key="mdr_report_key")
        assert route.call_count == 2
        assert not (tmp_path / "cache").exists()

    @respx.mock
    def test_no_matches_is_a_total_of_zero(self, openfda_dir):
        respx.get(url__regex=EVENT).mock(
            return_value=httpx.Response(404, json=_body(openfda_dir, "openfda_pma_NOT_FOUND.json"))
        )
        page = _client().search_all("/device/event.json", "q", key="mdr_report_key")
        assert (page.total, page.results) == (0, [])

    @respx.mock
    @pytest.mark.parametrize(
        "response",
        [
            httpx.Response(404, text="<pre>Cannot GET /device/event.json</pre>"),
            httpx.Response(410, json={"error": {"code": "GONE"}}),
        ],
    )
    def test_any_other_refusal_raises_rather_than_reading_as_no_reports(self, response):
        respx.get(url__regex=EVENT).mock(return_value=response)
        with pytest.raises(OpenFdaError, match="not a 'no matches' answer"):
            _client().search_all("/device/event.json", "q", key="mdr_report_key")

    @respx.mock
    def test_a_short_read_raises(self, openfda_dir):
        body = _body(openfda_dir, "openfda_event_K183133.json")
        body["meta"]["results"]["total"] = 3
        respx.get(url__regex=EVENT).mock(side_effect=_serve_pages(body))
        with pytest.raises(OpenFdaError, match="2 distinct of 3"):
            _client().search_all("/device/event.json", "q", key="mdr_report_key")

    @respx.mock
    def test_more_than_skip_can_reach_raises(self, openfda_dir):
        body = _body(openfda_dir, "openfda_event_K183133.json")
        body["meta"]["results"]["total"] = 43_040  # P980016's real total
        respx.get(url__regex=EVENT).mock(side_effect=_serve_pages(body))
        with pytest.raises(OpenFdaError, match="43040"):
            _client().search_all("/device/event.json", "q", key="mdr_report_key")


class TestBulkFile:
    def test_streams_every_record_across_chunk_boundaries(self, openfda_dir):
        body = _body(openfda_dir, "openfda_recall_bulk.json")
        got = list(ingest.stream_results(_zip(body), chunk_chars=97))
        assert got == body["results"]

    def test_a_truncated_file_raises(self):
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as archive:
            archive.writestr("data.json", '{"meta": {}, "results": [{"a": 1}, {"a": ')
        buffer.seek(0)
        with pytest.raises(OpenFdaError, match="ended"):
            list(ingest.stream_results(buffer))

    def _mock_downloads(self, openfda_dir, *, recall_records: int | None = None):
        recall = _body(openfda_dir, "openfda_recall_bulk.json")
        enforcement = _body(openfda_dir, "openfda_enforcement_bulk.json")
        index = _body(openfda_dir, "openfda_download_index.json")
        for name, body in (("recall", recall), ("enforcement", enforcement)):
            entry = index["results"]["device"][name]
            entry["total_records"] = len(body["results"])
            respx.get(entry["partitions"][0]["file"]).mock(
                return_value=httpx.Response(200, content=_zip(body).read())
            )
        if recall_records is not None:
            index["results"]["device"]["recall"]["total_records"] = recall_records
        respx.get("https://api.fda.gov/download.json").mock(
            return_value=httpx.Response(200, json=index)
        )
        return index

    @respx.mock
    def test_keeps_only_recalls_that_list_one_of_our_numbers(self, openfda_dir):
        self._mock_downloads(openfda_dir)
        recall, enforcement = ingest.pull_recalls(Settings(), sorted(DEVICES), now=NOW)
        kept = {json.loads(r)["product_res_number"] for r in recall.records}
        assert "Z-2088-2025" not in kept  # lists only K993825, not ours
        assert {"Z-1482-2024", "Z-0081-2019", "Z-2209-2024", "Z-1174-06"} <= kept
        assert recall.total_available == 13
        assert recall.source_last_updated == dt.date(2026, 12, 28)
        assert recall.submissions_checked == sorted(DEVICES)
        numbers = {json.loads(r)["recall_number"] for r in enforcement.records}
        assert numbers == kept - {"Z-0659-2027", "Z-1174-06"}  # no enforcement record

    @respx.mock
    def test_drops_the_number_lists_that_are_not_about_the_device(self, openfda_dir):
        self._mock_downloads(openfda_dir)
        recall, _ = ingest.pull_recalls(Settings(), sorted(DEVICES), now=NOW)
        for record in map(json.loads, recall.records):
            assert "k_number" not in record["openfda"]
            assert "code_info" not in record

    @respx.mock
    def test_a_file_shorter_than_the_index_says_raises(self, openfda_dir):
        self._mock_downloads(openfda_dir, recall_records=60_094)
        with pytest.raises(OpenFdaError, match="13 records, but the index says 60094"):
            ingest.pull_recalls(Settings(), sorted(DEVICES), now=NOW)

    @respx.mock
    def test_refuses_a_download_from_another_host(self, openfda_dir):
        index = self._mock_downloads(openfda_dir)
        index["results"]["device"]["recall"]["partitions"][0]["file"] = "https://evil.test/r.zip"
        respx.get("https://api.fda.gov/download.json").mock(
            return_value=httpx.Response(200, json=index)
        )
        with pytest.raises(OpenFdaError, match=r"evil\.test"):
            ingest.pull_recalls(Settings(), sorted(DEVICES), now=NOW)

    @respx.mock
    def test_a_failed_download_is_an_openfda_error(self, openfda_dir):
        index = self._mock_downloads(openfda_dir)
        url = index["results"]["device"]["recall"]["partitions"][0]["file"]
        respx.get(url).mock(return_value=httpx.Response(503))
        with pytest.raises(OpenFdaUnavailableError, match="503"):
            ingest.pull_recalls(Settings(), sorted(DEVICES), now=NOW)


class TestPullEvents:
    @respx.mock
    def test_a_supplement_is_searched_by_its_base_number(self, openfda_dir):
        # Reports carry "P130020"; "P130020/S005" matches nothing (checked live).
        route = respx.get(url__regex=EVENT).mock(
            side_effect=_serve_pages(_body(openfda_dir, "openfda_event_P130020.json"))
        )
        (pull,) = ingest.pull_events(_client(), ["P130020/S005"], now=NOW)
        assert route.calls.last.request.url.params["search"] == 'pma_pmn_number:"P130020"'
        assert pull.submissions_checked == ["P130020/S005"]
        assert pull.total_available == 1

    @respx.mock
    def test_no_reports_is_still_a_dated_pull(self, openfda_dir):
        respx.get(url__regex=EVENT).mock(
            return_value=httpx.Response(404, json=_body(openfda_dir, "openfda_pma_NOT_FOUND.json"))
        )
        (pull,) = ingest.pull_events(_client(), ["K250902"], now=NOW)
        assert (pull.total_available, pull.records, pull.fetched_at) == (0, [], NOW)

    @respx.mock
    def test_the_reporter_s_contact_details_are_not_stored(self, openfda_dir):
        body = _body(openfda_dir, "openfda_event_K183133.json")
        for row in body["results"]:
            row["manufacturer_contact_l_name"] = "SOMEBODY"
        respx.get(url__regex=EVENT).mock(side_effect=_serve_pages(body))
        (pull,) = ingest.pull_events(_client(), ["K183133"], now=NOW)
        assert not any("SOMEBODY" in r for r in pull.records)


class TestListedNumbers:
    @pytest.mark.parametrize(
        ("raw", "base", "supplement"),
        [
            ("K213857", "K213857", ""),
            (" k213857 ", "K213857", ""),
            ("DEN250057", "DEN250057", ""),
            ("P130020/S005", "P130020", "S005"),
            ("P980016S713", "P980016", "S713"),
            ("P980016/S37", "P980016", "S037"),
            ("P010032-S023", "P010032", "S023"),
            ("P050052/SO52", "P050052", "S052"),
            ("PMA-P900023", "P900023", ""),
            ("P210040/A005", "P210040", "A005"),
            ("P010012-Rene", "P010012", "-RENE"),
        ],
    )
    def test_reads_the_spellings_the_fda_files_use(self, raw, base, supplement):
        assert ingest.parse_number(raw) == ingest.ListedNumber(raw, base, supplement)

    @pytest.mark.parametrize("raw", ["P8600004", "BK090074", "", None, "K12345"])
    def test_a_malformed_number_is_not_guessed_at(self, raw):
        assert ingest.parse_number(raw) is None


def _link(openfda_dir, submission: str, record: dict, kind: str):
    source = links.recall_source(record) if kind == "recall" else links.event_source(record)
    return links.link(DEVICES[submission], source, links.load_company_lookup(Settings()))


class TestLinkRule:
    @pytest.mark.parametrize(
        ("submission", "fixture", "reports", "status", "agrees_on"),
        [
            ("K213857", "K213857", 37, "accepted", ["maker", "brand", "product_code"]),
            ("K183268", "K183268", 3, "needs_review", []),
            ("K183133", "K183133", 2, "needs_review", []),
            ("K213642", "K213642", 202, "accepted", ["maker"]),
        ],
    )
    def test_the_spike_s_event_cases(
        self, openfda_dir, submission, fixture, reports, status, agrees_on
    ):
        rows = _body(openfda_dir, f"openfda_event_{fixture}.json")["results"]
        got = [_link(openfda_dir, submission, r, "event") for r in rows]
        assert len(got) == reports
        assert {(link.status, tuple(link.agrees_on)) for link in got} == {
            (status, tuple(agrees_on))
        }

    @pytest.mark.parametrize(
        ("submission", "recall", "method", "status"),
        [
            ("K222312", "Z-1482-2024", "k_number", "accepted"),
            # "BD DIAGNOSTICS" on the list, "Becton Dickinson & Co." in the recall.
            ("P950009", "Z-0081-2019", "pma_number", "accepted"),
            # Same maker and product code, but another supplement: another device.
            ("P980016/S939", "Z-2209-2024", "pma_base", "needs_review"),
            ("P130020/S005", "Z-0328-2027", "pma_base", "needs_review"),
            ("P000041", "Z-1174-06", "pma_base", "needs_review"),
        ],
    )
    def test_recall_cases(self, openfda_dir, submission, recall, method, status):
        rows = _body(openfda_dir, "openfda_recall_bulk.json")["results"]
        (record,) = [r for r in rows if r["product_res_number"] == recall]
        link = _link(openfda_dir, submission, record, "recall")
        assert (link.method, link.status) == (method, status)

    @pytest.mark.parametrize(
        ("submission", "recall", "status", "agrees_on"),
        [
            # Checked to be one company under two names (config/company_aliases.yaml).
            ("K161959", "Z-0820-2020", "accepted", ["maker", "product_code"]),
            ("K203448", "Z-0221-2026", "accepted", ["maker", "product_code"]),
            ("K223830", "Z-0438-2026", "accepted", ["maker", "product_code"]),
            # Another company's name and brand: LLZ is shared by hundreds of devices.
            ("K170250", "Z-1243-2026", "needs_review", ["product_code"]),
        ],
    )
    def test_a_product_code_alone_goes_to_review(
        self, openfda_dir, submission, recall, status, agrees_on
    ):
        """ADR 0029. These were the four makers accepted on the code alone."""
        rows = _body(openfda_dir, "openfda_recall_code_only.json")["results"]
        (record,) = [r for r in rows if r["product_res_number"] == recall]
        link = _link(openfda_dir, submission, record, "recall")
        assert (link.status, link.agrees_on) == (status, agrees_on)

    def test_a_curated_maker_accepts_only_its_own_reports(self, openfda_dir):
        """BD's reports are accepted; those naming TriPath, or no maker, wait for a person."""
        rows = _body(openfda_dir, "openfda_event_P950009.json")["results"]
        got = [_link(openfda_dir, "P950009", r, "event") for r in rows]
        assert [link.status for link in got].count("accepted") == 7
        assert all(link.agrees_on == ["maker"] for link in got if link.status == "accepted")
        assert [link.status for link in got].count("needs_review") == 5

    def test_no_shared_number_is_no_link(self, openfda_dir):
        row = _body(openfda_dir, "openfda_event_K183133.json")["results"][0]
        assert _link(openfda_dir, "K213857", row, "event") is None

    @pytest.mark.parametrize(
        ("ours", "theirs", "agree"),
        [
            ("GE Healthcare", "GE HEALTHCARE AUSTRIA GMBH & CO OG", True),
            ("Laralab", "Abbott Laboratories", True),  # config/company_aliases.yaml
            ("Medical Imaging Corp", "Medical Device Business Services", False),
            ("Shanghai United Imaging Healthcare", "Shanghai Microport Medical", False),
            ("Shanghai United Imaging Healthcare", "Shanghai United Imaging Intelligence", True),
            ("Siemens Healthineers", "", False),
            # Names from the FDA list that share only a common first word.
            ("AI Medical AG", "AI Metrics, LLC", False),
            ("Smart Soft Healthcare AD", "Smart Alfa Teknoloji San. Ve Tic. A.S.", False),
            ("Precision AI Pty Ltd", "Precision Medical Ventures, Inc. Dba Revealdx", False),
            ("Surgical Information Sciences, Inc.", "Surgical Theater, Inc.", False),
            ("INTELLIGENT RETINAL IMAGING SYSTEMS, LLC", "Intelligent Ultrasound Limited", False),
            ("Quantitative Insights, Inc", "Quantitative Radiology Solutions, LLC", False),
            ("Xiamen Manteia Technology LTD.", "Xiamen Inno Medical Technology Co., Ltd.", False),
            ("Smart Soft Healthcare", "Smart Soft Healthcare AD", True),
        ],
    )
    def test_maker_agreement(self, ours, theirs, agree):
        lookup = links.load_company_lookup(Settings())
        assert links.maker_agrees([ours], [theirs], lookup) is agree

    @pytest.mark.parametrize(
        ("name", "text", "agree"),
        [
            ("HeartFlow Analysis", "HEARTFLOW ANALYSIS", True),
            ("Voluson S6, Voluson S8", "Voluson S8 ultrasound system", True),
            ("Voluson S6, Voluson S8", "Voluson S80", False),
            ("CT System", "Another maker's CT system", False),
            ("AI-Rad Companion", "TENSIONLOC COLLAR AND PLUG IMPLANT 7MM", False),
            ("HeartFlow Analysis", "", False),
        ],
    )
    def test_brand_agreement(self, name, text, agree):
        assert links.brand_agrees(name, [text]) is agree


def _pull(source: str, submissions: list[str], body: dict, *, at=NOW):
    return ingest.pull_record(
        source=source,
        query="q",
        submissions=submissions,
        total=len(body["results"]),
        records=body["results"],
        last_updated=dt.date(2026, 12, 28),
        now=at,
    )


class TestBuild:
    def _build(self, openfda_dir, *extra, devices=None):
        pulls = [
            _pull("recall", sorted(DEVICES), _body(openfda_dir, "openfda_recall_bulk.json")),
            _pull("enforcement", [], _body(openfda_dir, "openfda_enforcement_bulk.json")),
            *(
                _pull("event", [n], _body(openfda_dir, f"openfda_event_{n}.json"))
                for n in ("K213857", "K183268")
            ),
            _pull("event", ["K250902"], {"results": []}),
            *extra,
        ]
        return links.build(
            pulls,
            list((devices or DEVICES).values()),
            links.load_company_lookup(Settings()),
            now=NOW,
        )

    def test_a_recall_listing_two_devices_is_one_recall(self, openfda_dir):
        built = self._build(openfda_dir)
        rows = [r for r in built.recalls if r.recall_number == "Z-1482-2024"]
        assert sorted(r.submission_number for r in rows) == ["K190387", "K222312"]
        lines = safety_lines([s.model_dump() for s in built.summaries], rows)
        assert any("1 distinct recall(s) from 1 action(s)" in line for line in lines)

    def test_the_class_comes_from_enforcement_or_stays_unknown(self, openfda_dir):
        by_number = {r.recall_number: r for r in self._build(openfda_dir).recalls}
        assert by_number["Z-1482-2024"].recall_class == "II"
        assert by_number["Z-0081-2019"].recall_class == "III"
        assert by_number["Z-0659-2027"].recall_class is None

    def test_a_recall_begun_before_the_clearance_is_marked(self, openfda_dir):
        built = self._build(openfda_dir)
        (row,) = [r for r in built.recalls if r.submission_number == "K213583"]
        assert row.date_initiated == dt.date(2021, 7, 15)
        assert row.predates_clearance is True
        (summary,) = [s for s in built.summaries if s.submission_number == "K213583"]
        assert (summary.recalls, summary.recalls_predating_clearance) == (1, 1)

    def test_review_rows_are_kept_and_counted_apart(self, openfda_dir):
        summaries = {s.submission_number: s for s in self._build(openfda_dir).summaries}
        s = summaries["K183268"]
        assert (s.events_status, s.events, s.events_needs_review) == ("needs_review_only", 0, 3)
        s = summaries["K213857"]
        assert (s.events_status, s.events, s.events_needs_review) == ("linked", 37, 0)
        assert (s.deaths, s.injuries, s.malfunctions, s.other_events) == (0, 5, 32, 0)

    def test_none_found_and_not_checked_are_different(self, openfda_dir):
        summaries = {s.submission_number: s for s in self._build(openfda_dir).summaries}
        s = summaries["K250902"]
        assert (s.events_status, s.events, s.events_checked_at) == ("none_found", 0, NOW)
        s = summaries["K222312"]
        assert (s.events_status, s.events, s.events_checked_at) == ("not_checked", None, None)

    def test_a_device_added_after_the_recall_pull_is_not_checked(self, openfda_dir):
        new = links.Device("K999999", "New", ("New Co",), "QAS", dt.date(2026, 12, 30))
        built = self._build(openfda_dir, devices={**DEVICES, "K999999": new})
        (s,) = [s for s in built.summaries if s.submission_number == "K999999"]
        assert (s.recalls_status, s.recalls) == ("not_checked", None)

    def test_the_newest_pull_wins(self, openfda_dir):
        later = NOW + dt.timedelta(days=7)
        body = _body(openfda_dir, "openfda_event_K213857.json")
        body["results"] = body["results"][:36]  # a report was withdrawn
        built = self._build(openfda_dir, _pull("event", ["K213857"], body, at=later))
        (s,) = [s for s in built.summaries if s.submission_number == "K213857"]
        assert (s.events, s.events_checked_at) == (36, later)

    @pytest.mark.parametrize("written", ["K250902, K213857", "510(K) K213857"])
    def test_a_report_whose_number_cannot_be_read_goes_to_review(self, openfda_dir, written):
        # The search matched it, so it is neither dropped nor allowed to stop the build.
        body = _body(openfda_dir, "openfda_event_K213857.json")
        body["results"][0]["pma_pmn_number"] = written
        later = NOW + dt.timedelta(days=7)
        built = self._build(openfda_dir, _pull("event", ["K213857"], body, at=later))
        (row,) = [e for e in built.events if e.listed_numbers == [written]]
        assert (row.link_method, row.link_status) == ("k_number", "needs_review")
        (s,) = [s for s in built.summaries if s.submission_number == "K213857"]
        assert (s.events, s.events_needs_review) == (36, 1)

    def test_an_old_check_does_not_look_current(self, openfda_dir):
        """A device that left the mart keeps its last check, however old."""
        old = NOW - dt.timedelta(days=360)
        pull = _pull("event", ["K190387"], {"results": []}, at=old)
        built = self._build(openfda_dir, pull)
        text = "\n".join(safety_lines([s.model_dump() for s in built.summaries], built.recalls))
        assert (
            "events: 4 device(s) checked, last on 2026-12-31 · 1 older, back to 2026-01-05"
        ) in text

    def test_checks_made_the_same_day_are_all_current(self, openfda_dir):
        built = self._build(openfda_dir)
        text = "\n".join(safety_lines([s.model_dump() for s in built.summaries], built.recalls))
        assert "events: 3 device(s) checked, last on 2026-12-31\n" in text
        assert "older" not in text

    def test_no_column_is_a_rate(self):
        from registry.schemas import DeviceSafetyRecord

        assert not [f for f in DeviceSafetyRecord.model_fields if "rate" in f or "per_" in f]


@pytest.mark.spark
class TestTables:
    def test_append_then_rebuild_offline(self, spark, lakehouse, openfda_dir, monkeypatch):
        from registry import tables
        from registry.schemas import TABLE_MODELS, spark_schema_for

        monkeypatch.setattr(
            links, "read_devices", lambda *_: [DEVICES["K213857"], DEVICES["K222312"]]
        )
        numbers = ["K213857", "K222312"]
        pulls = [
            _pull("recall", numbers, _body(openfda_dir, "openfda_recall_bulk.json")),
            _pull("enforcement", [], _body(openfda_dir, "openfda_enforcement_bulk.json")),
            _pull("event", ["K213857"], _body(openfda_dir, "openfda_event_K213857.json")),
        ]
        for _ in range(2):  # bronze appends; silver does not double
            ingest.append(spark, lakehouse, pulls)
        built = links.run(spark, lakehouse)
        assert tables.read_table(spark, lakehouse, ingest.BRONZE_TABLE).count() == 6
        events = tables.read_table(spark, lakehouse, links.EVENTS_TABLE)
        assert events.count() == len(built.events) == 37
        recalls = tables.read_table(spark, lakehouse, links.RECALLS_TABLE)
        assert [r["submission_number"] for r in recalls.collect()] == ["K222312"]
        for name in (links.EVENTS_TABLE, links.RECALLS_TABLE, links.SUMMARY_TABLE):
            got = [
                (f.name, f.dataType.simpleString())
                for f in tables.read_table(spark, lakehouse, name).schema
            ]
            want = [
                (f.name, f.dataType.simpleString()) for f in spark_schema_for(TABLE_MODELS[name])
            ]
            assert got == want

    def test_building_before_any_pull_says_what_to_run(self, spark, lakehouse):
        with pytest.raises(ValueError, match="fetch-safety"):
            links.run(spark, lakehouse)

    def test_the_inspect_section_does_not_read_none_as_safe(self, openfda_dir):
        built = TestBuild()._build(openfda_dir)
        text = "\n".join(safety_lines([s.model_dump() for s in built.summaries], built.recalls))
        assert "none found" in text
        assert "not evidence that a device is safe" in text


@pytest.mark.live_network
class TestLive:
    """Hits api.fda.gov; never runs in CI. Reads only, records nothing."""

    def test_a_long_result_is_read_whole(self):
        page = OpenFdaClient(Settings()).search_all(
            "/device/event.json", 'pma_pmn_number:"K213642"', key="mdr_report_key"
        )
        assert page.total >= 202
        assert len(page.results) == page.total

    def test_the_index_still_lists_the_bulk_files(self):
        with httpx.Client() as http:
            for name in ("recall", "enforcement"):
                assert ingest.bulk_files(http, Settings(), name).urls
