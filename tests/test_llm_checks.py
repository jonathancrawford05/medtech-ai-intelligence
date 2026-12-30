"""The deterministic checks (PR 4D; ADR 0022 Decision 4), on the recorded spike slice.

Real text and real model answers: ``tests/fixtures/llm_extraction`` holds the pages
the model was sent and what ``qwen3:14b`` returned (prompt ``4d-spike-4``). Where a
test needs a value the recorded answers do not contain (a one-sided interval in the
new schema, a threshold marked ``is_result=false``), it builds a candidate by hand
against a real page, and says so.
"""

from __future__ import annotations

import csv
import json
import typing as t
from pathlib import Path

import pytest

from registry import schemas
from registry.llm_extraction import checks as C
from registry.llm_extraction.pages import Page, select_pages

LLM = Path(__file__).parent / "fixtures" / "llm_extraction"


def _pages(number: str) -> list[Page]:
    doc = json.loads((LLM / "documents" / f"{number}.json").read_text())
    return [Page(p["page"], p["text"]) for p in doc["pages"]]


def _response(number: str) -> dict:
    return json.loads((LLM / "responses" / f"{number}.json").read_text())


def _checked(number: str, pages: list[Page] | None = None) -> list[C.Checked]:
    r = _response(number)
    return C.check_response(r["content"], r["prompt_version"], pages or _pages(number))


def _metrics(number: str) -> list[C.Checked]:
    return [c for c in _checked(number) if c.candidate.field == "metric"]


def _gold() -> list[dict]:
    with (LLM / "gold_set_v1.csv").open(newline="") as fh:
        return list(csv.DictReader(fh))


def _gold_match(row: dict) -> C.Checked:
    """The recorded value a gold row judged (same figure, measure, setting and label)."""
    for c in _checked(row["submission_number"]):
        cand = c.candidate
        if c.status == "duplicate":
            continue
        if row["field"].startswith("metric:"):
            metric, setting = row["field"].removeprefix("metric:").split("/")
            if (
                cand.field == "metric"
                and cand.metric == metric
                and cand.setting == setting
                and cand.label == row["label"]
                and cand.value_number == float(row["value"])
            ):
                return c
        elif cand.field == row["field"] and cand.value_text == row["value"].lower():
            return c
    raise AssertionError(f"gold row {row['row']} has no recorded value")


class TestStatusVocabulary:
    def test_the_statuses_are_the_schema_literal(self):
        assert set(t.get_args(schemas.CheckStatus)) == C.STATUSES

    def test_accept_reject_and_drop_partition_the_statuses(self):
        assert C.ACCEPT.isdisjoint(C.REJECT) and C.ACCEPT.isdisjoint(C.DROP)
        assert C.REVIEW <= C.ACCEPT

    def test_the_silver_validator_agrees_on_what_is_accepted(self):
        assert schemas._ACCEPTED_STATUSES == C.ACCEPT


class TestNormalisation:
    def test_strict_folds_case_dashes_quotes_and_spacing(self):
        assert C.strict(
            "Sensitivity  \N{LEFT DOUBLE QUOTATION MARK}93.6%\N{RIGHT DOUBLE QUOTATION MARK} (90.9 \N{EN DASH} 95.6)"
        ) == ('sensitivity "93.6%" (90.9 - 95.6)')

    def test_control_characters_read_as_spaces(self):
        assert C.strict("a\x01b") == "a b"

    def test_loose_keeps_letters_digits_percent_and_point(self):
        assert C.loose("75 .9% per -protocol") == "75.9%perprotocol"

    def test_numbers_close_an_artefact_space_at_the_point(self):
        """K213657's text layer writes 71.8% as "71. 8%"."""
        assert 71.8 in C.numbers_in("79.4% (95% CI: 71. 8%-86.2%)")

    def test_numbers_read_thousands_separators(self):
        assert C.numbers_in("2,460 unique patients") == [2460.0]


class TestPortedLadder:
    """The spike scorer's statuses, recomputed: the gold set recorded each row's."""

    def test_reproduces_the_spike_status_on_57_of_58_gold_rows(self):
        mismatches = [
            (r["row"], r["check_status"], _gold_match(r).quote_status)
            for r in _gold()
            if _gold_match(r).quote_status != r["check_status"]
        ]
        # Row 11 (K250151, "Data Source Center 4 ..."): the header run sits ~180
        # normalised characters before "center 4", past the 150 gap, so the row is
        # found by its numbers instead. Both statuses accept and flag for review.
        assert mismatches == [("11", "ok_gapped", "ok_numbers")]

    def test_the_one_mismatch_makes_the_same_decision(self):
        row = next(r for r in _gold() if r["row"] == "11")
        checked = _gold_match(row)
        assert checked.accepted and checked.needs_review

    def test_the_page_is_where_the_quote_was_found(self):
        """Never the model's word: the spike asked for pages and was wrong a third of the time."""
        row = next(r for r in _gold() if r["row"] == "1")  # Withings, p13
        assert _gold_match(row).pages == [13]

    def test_a_gapped_quote_across_a_page_break_spans_both_pages(self):
        """K251221 row 9: the sentence breaks over the page footer between p9 and p10."""
        row = next(r for r in _gold() if r["row"] == "9")
        checked = _gold_match(row)
        assert checked.quote_status == "ok_gapped"
        assert checked.pages == [9, 10]

    def test_loose_matching_absorbs_pdf_spacing(self):
        """K223073 row 29: "multi -center" in the text layer."""
        row = next(r for r in _gold() if r["row"] == "29")
        assert _gold_match(row).quote_status == "ok_loose"


class TestFabricationIsRejected:
    """Finding 0023 failure modes 1 and 3: every invented figure must die here."""

    def test_k251218_every_invented_result_is_rejected(self):
        """A test list without results: five ~98% "other" metrics, no number in any quote."""
        metrics = _metrics("K251218")
        assert len(metrics) == 5
        assert {m.status for m in metrics} == {"value_not_in_quote"}
        assert not any(m.accepted for m in metrics)

    def test_k233253_the_image_table_figures_are_rejected(self):
        """eCART: "test characteristics ... are shown in" a figure; the model wrote AUCs."""
        metrics = _metrics("K233253")
        assert [m.candidate.value_number for m in metrics] == [0.87, 0.86, 0.87, 0.86, 0.87, 0.86]
        assert {m.status for m in metrics} == {"quote_not_found", "duplicate"}
        assert not any(m.accepted for m in metrics)

    def test_k233253_the_invented_cohort_size_is_rejected(self):
        size = next(c for c in _checked("K233253") if c.candidate.field == "sample_size")
        assert size.candidate.value_number == 120_000
        assert size.status == "quote_not_found"

    def test_k182456_the_cipher_page_never_reaches_the_model(self):
        """Both located pages are a font cipher: nothing is sent, so nothing is extracted."""
        doc = json.loads((LLM / "documents" / "K182456.json").read_text())
        texts = {p["page"]: p["text"] for p in doc["pages"]}
        page_texts = [texts.get(n, "") for n in range(1, max(texts) + 1)]
        selection = select_pages(page_texts, texts, max_chars=40_000)
        assert selection.pages == []
        assert selection.garbled == [7, 8]

    def test_k182456_even_unfiltered_its_figures_are_rejected(self):
        """Belt and braces: the three 98.1% metrics read off the cipher fail the checks."""
        metrics = _metrics("K182456")
        assert [m.candidate.value_number for m in metrics] == [98.1, 98.1, 98.1]
        assert not any(m.accepted for m in metrics)

    def test_k182456_unfiltered_the_cipher_quote_would_pass_as_text(self):
        """Why the garble test exists: a copied cipher sentence *is* a substring of
        the page, so the quote check alone accepts the endpoint read off it."""
        endpoint = next(c for c in _checked("K182456") if c.candidate.field == "clinical_endpoint")
        assert endpoint.accepted

    def test_no_recorded_fabrication_survives_anywhere(self):
        """Every metric in the three fabrication documents, across every status."""
        for number in ("K251218", "K233253", "K182456"):
            assert not [m for m in _metrics(number) if m.accepted], number


class TestRulesTheGoldSetAdded:
    def test_a_metric_whose_quote_and_label_never_name_it_is_rejected(self):
        """The six "name looks wrong" gold rows: 0 / 6 were right."""
        rows = [r for r in _gold() if r["why_sampled"] == "metric: name looks wrong"]
        assert len(rows) == 6
        assert {_gold_match(r).status for r in rows} == {"measure_not_named"}

    def test_the_named_measure_rule_never_rejects_a_plain_accept(self):
        rows = [r for r in _gold() if r["why_sampled"] == "metric: plain accept"]
        assert len(rows) == 8
        assert all(_gold_match(r).accepted for r in rows)

    def test_a_label_naming_the_measure_is_enough(self):
        """K243866 row 8: the quote is a bare table row ("2% 0.558 0.992"), the label says PPV."""
        row = next(r for r in _gold() if r["row"] == "8")
        assert _gold_match(row).status == "ok"

    def test_short_measure_names_must_stand_alone(self):
        cand = C.Candidate(
            "metric", "Caucasian patients 0.91", metric="auc", label="x", value_number=0.91
        )
        assert not C.names_measure(cand)
        assert C.names_measure(C.Candidate("metric", "AUC 0.91", metric="auc", label="x"))

    def test_a_zero_triple_is_rejected(self):
        """K250151 row 14: "0 (0-0)" built from a "-" cell."""
        row = next(r for r in _gold() if r["row"] == "14")
        checked = _gold_match(row)
        assert checked.quote_status == "ok_numbers"
        assert checked.status == "zero_triple"

    def test_an_invented_upper_bound_is_rejected(self):
        """K182149: "93.5% with a lower one-sided 95% CI of 87.8%"; the model wrote 96.6 too."""
        sens = next(m for m in _metrics("K182149") if m.candidate.metric == "sensitivity")
        assert (sens.candidate.ci_low, sens.candidate.ci_high) == (87.8, 96.6)
        assert sens.status == "value_not_in_quote"

    def test_a_one_sided_bound_in_the_new_schema_is_accepted(self):
        """Hand-built (the recorded answers predate ci_sided) against K182149's real page."""
        cand = C.Candidate(
            "metric",
            "The per vessel sensitivity of FFRangio™ was 93.5% with a lower one-sided 95% CI of 87.8%.",
            metric="sensitivity",
            label="sensitivity",
            value_number=93.5,
            ci_low=87.8,
            ci_sided="lower",
            applies_to="subject_device",
            setting="standalone",
            is_result=True,
        )
        (checked,) = C.check([cand], C.DocumentText(_pages("K182149")))
        assert checked.status == "ok"

    def test_ci_side_must_agree_with_the_bounds(self):
        cand = C.Candidate(
            "metric",
            "The per vessel sensitivity of FFRangio™ was 93.5% with a lower one-sided 95% CI of 87.8%.",
            metric="sensitivity",
            label="sensitivity",
            value_number=93.5,
            ci_low=87.8,
            ci_sided="two",
            is_result=True,
        )
        (checked,) = C.check([cand], C.DocumentText(_pages("K182149")))
        assert checked.status == "ci_inconsistent"

    def test_a_threshold_marked_as_not_a_result_is_rejected(self):
        """K241633 row 19: "within +/- 3 BPM ARMS" is the hypothesis, not the achieved value."""
        cand = C.Candidate(
            "metric",
            "The hypothesis that the IVC App can measure PR within ± 3 BPM ARMS is accepted.",
            metric="arms",
            label="ARMS",
            value_number=3,
            is_result=False,
        )
        (checked,) = C.check([cand], C.DocumentText(_pages("K241633")))
        assert checked.quote_status == "ok"
        assert checked.status == "not_a_result"

    def test_the_same_figure_named_as_its_own_measure_is_accepted(self):
        """The ARMS row, named as the schema now asks, passes the name rule."""
        cand = C.Candidate(
            "metric",
            "The hypothesis that the IVC App can measure PR within ± 3 BPM ARMS is accepted.",
            metric="arms",
            label="ARMS",
            value_number=3,
            is_result=True,
        )
        (checked,) = C.check([cand], C.DocumentText(_pages("K241633")))
        assert checked.status == "ok"


class TestDuplicatesAndScalars:
    def test_the_runaway_documents_exact_duplicates_are_dropped(self):
        """K230842: 78 metric rows, 58 of them exact duplicates (finding 0023 failure mode 7)."""
        metrics = _metrics("K230842")
        assert len(metrics) == 78
        assert sum(m.status == "duplicate" for m in metrics) == 58

    def test_a_false_without_a_quote_is_rejected(self):
        """K191370: `false` for multi-site and demographics, no sentence behind either."""
        unsupported = {
            c.candidate.field: c.status
            for c in _checked("K191370")
            if c.candidate.field in ("multi_site", "demographics_disclosed")
        }
        assert unsupported == {"multi_site": "no_quote", "demographics_disclosed": "no_quote"}

    def test_performance_not_reported_needs_no_quote(self):
        cand = C.Candidate("performance_reported", None, value_text="false", value_bool=False)
        (checked,) = C.check([cand], C.DocumentText(_pages("K171056")))
        assert checked.status == "absent" and checked.accepted

    def test_but_not_when_metrics_were_listed(self):
        metric = C.Candidate("metric", "x", metric="other", label="x", value_number=1.0)
        absent = C.Candidate("performance_reported", None, value_text="false", value_bool=False)
        checked = C.check([metric, absent], C.DocumentText(_pages("K171056")))
        assert checked[1].status == "no_quote"

    def test_a_sample_size_must_be_written_in_its_quote(self):
        """K230812: 321 proposed, the quote says 274 patients."""
        size = next(c for c in _checked("K230812") if c.candidate.field == "sample_size")
        assert size.candidate.value_number == 321
        assert size.status == "value_not_in_quote"

    def test_a_rescaled_value_is_accepted_but_flagged(self):
        cand = C.Candidate(
            "metric", "AUC 0.95", metric="auc", label="AUC", value_number=95.0, is_result=True
        )
        doc = C.DocumentText([Page(1, "The AUC 0.95 was observed on the hold-out set.")])
        (checked,) = C.check([cand], doc)
        assert checked.status == "ok_rescaled"
        assert checked.accepted and checked.needs_review


class TestCandidates:
    def test_spike_answers_carry_no_attribution_and_infer_the_side(self):
        cands = C.candidates(_response("K161772")["content"], C.SPIKE_PROMPT_VERSION)
        lower = next(c for c in cands if c.field == "metric" and c.ci_high is None and c.ci_low)
        assert lower.ci_sided == "lower"
        assert lower.applies_to is None and lower.is_result is None

    def test_null_and_not_stated_scalars_are_not_candidates(self):
        cands = C.candidates(_response("K182456")["content"], C.SPIKE_PROMPT_VERSION)
        assert {c.field for c in cands} == {"metric", "performance_reported", "clinical_endpoint"}

    def test_current_prompt_answers_must_match_the_schema(self):
        bad = json.dumps({"performance_reported": {"value": True, "quote": "x"}})
        with pytest.raises(ValueError):
            C.candidates(bad, "4d.1")


class TestFirstLiveRunFixes:
    """Checks 4d.2, from the first 4d.1 run on the 11 confirmed devices (finding 0024).

    Those documents' pages are not in the fixtures, so each test builds its page
    from the quote the run reported: what is tested is the rule, not the locating.
    """

    def _one(self, cand: C.Candidate) -> C.Checked:
        (checked,) = C.check([cand], C.DocumentText([Page(1, cand.quote or "")]))
        return checked

    def test_a_score_threshold_is_not_a_rescaled_proportion(self):
        """K233253: "an eCART of 93" filed as an observed rate of 0.93 was accepted."""
        cand = C.Candidate(
            "metric",
            "Default thresholds are set to an eCART of 93 and 97, respectively, for "
            "moderate and high risk categorization.",
            metric="other",
            label="observed rate of deterioration",
            value_number=0.93,
            is_result=True,
        )
        assert self._one(cand).status == "value_not_in_quote"

    def test_a_proportion_written_as_a_percentage_is_still_rescaled(self):
        cand = C.Candidate(
            "metric",
            "a sensitivity of 95% was observed",
            metric="sensitivity",
            label="sensitivity",
            value_number=0.95,
            is_result=True,
        )
        assert self._one(cand).status == "ok_rescaled"

    def test_the_recorded_fraction_case_stays_rescaled(self):
        """K233666: sensitivity 78 against "a sensitivity of 0.78"."""
        rescaled = [m for m in _metrics("K233666") if m.status == "ok_rescaled"]
        assert [m.candidate.value_number for m in rescaled] == [78.0]

    def test_a_qualified_acronym_names_its_measure(self):
        """K233216: "PPPV was 12% (95% CI: 11-14%)" was rejected as not naming ppv."""
        cand = C.Candidate(
            "metric",
            "PPPV was 12% (95% CI: 11-14%)",
            metric="ppv",
            label="PPPV",
            value_number=12.0,
            ci_low=11.0,
            ci_high=14.0,
            ci_sided="two",
            is_result=True,
        )
        assert self._one(cand).status == "ok"

    def test_a_four_letter_acronym_still_stands_alone(self):
        cand = C.Candidate("metric", "no patient harms 3", metric="arms", label="x", value_number=3)
        assert not C.names_measure(cand)

    def test_a_lead_time_filed_as_a_mean_difference_is_still_rejected(self):
        """K200717: "Lead-time (true positive alerts) 3.0 hours" is not a mean difference."""
        cand = C.Candidate(
            "metric",
            "Lead-time  (true positive alerts) 3.0 hours 1.6 hours 4.8 hours",
            metric="mean_difference",
            label="Lead-time (true positive alerts)",
            value_number=3.0,
            ci_low=1.6,
            ci_high=4.8,
            ci_sided="two",
            is_result=True,
        )
        assert self._one(cand).status == "measure_not_named"

    def test_the_string_null_is_no_quote(self):
        """K183646: performance_reported false with the quote "null"."""
        (cand,) = C.candidates(
            json.dumps({"performance_reported": {"value": False, "quote": "null"}}),
            C.SPIKE_PROMPT_VERSION,
        )
        assert cand.quote is None
        (checked,) = C.check([cand], C.DocumentText([Page(1, "text")]))
        assert checked.status == "absent"


class TestADifferenceIsNotAMeasure:
    """Checks 4d.3: how far one sensitivity is from another is not a sensitivity
    (finding 0028). Every quote is a real sentence from the Summary named beside it.
    """

    def _status(self, quote: str, value: float, metric: str = "sensitivity", **kw) -> str:
        cand = C.Candidate(
            "metric",
            quote,
            metric=metric,
            label=kw.pop("label", metric),
            value_number=value,
            is_result=True,
            **kw,
        )
        (checked,) = C.check([cand], C.DocumentText([Page(1, quote)]))
        return checked.status

    def test_k250902_a_superiority_over_the_predicate_is_rejected(self):
        """The recorded answer and page: "plaque localization sensitivity superiority
        compared to ... (predicate) ... was 0.151". It shipped as K250902's sensitivity
        (finding 0027)."""
        (found,) = [m for m in _metrics("K250902") if m.candidate.metric == "sensitivity"]
        assert found.candidate.value_number == 0.151
        assert "superiority compared to" in found.candidate.quote
        assert found.status == "is_difference"
        assert not found.accepted

    @pytest.mark.parametrize(
        ("metric", "value", "quote"),
        [
            # K223133
            ("sensitivity", 0.076, "Average sensitivity across all readers increased by 0.076."),
            # K223133
            (
                "sensitivity",
                0.097,
                "Site I demonstrated an average sensitivity improvement of 0.097",
            ),
            # K232496
            (
                "sensitivity",
                21.28,
                "The difference between the device and non - expert sensitivity was 21.28%",
            ),
            # K201019
            ("sensitivity", 9.0, "The difference in observed sensitivity was +9.0%"),
            # K242130
            ("sensitivity", 0.511, "Sensitivity shows a non-significant increase of 0.511%"),
            # K253884
            ("specificity", -0.001, "Specificity: Difference = -0.001 [-0.024, 0.022]"),
            # K212616: the measure is named after the figure
            ("specificity", 24.0, "a significant increase (24%) in specificity"),
            # K242130
            ("sensitivity", 0.6, "a significant increase in sensitivity (0.6%), and"),
            # K221564
            ("sensitivity", 0.04, "(0.02 increase, with 0.04 sensitivity improvement and 0.01"),
            # K241232
            ("specificity", -3.2, "SOC 91.1% (1027/1127) (89.3%; 93.2%) Difference -3.2%"),
            # K251769
            ("sensitivity", 14.0, "Use of RevealAI-Lung increased sensitivity by 14 points"),
            # K261378
            ("sensitivity", 0.0663, "boosting reader sensitivity by up to +0.0663 (consolidation)"),
            # K182373
            ("sensitivity", 0.05, "Sensitivity, for non-inferiority margin delta = 0.05"),
        ],
    )
    def test_real_differences_are_rejected(self, metric, value, quote):
        assert self._status(quote, value, metric) == "is_difference"

    @pytest.mark.parametrize(
        ("metric", "value", "quote"),
        [
            # K212519: both ends of an improvement are sensitivities
            (
                "sensitivity",
                63.0,
                "reader sensitivity improved from 49.8% (39.5%, 60.6%) to 63.0% (52.0%, 74.8%).",
            ),
            # K241725
            (
                "specificity",
                0.980,
                "the overall specificity under aided conditions shows an increase to 0.980 from "
                "0.974 in unaided",
            ),
            # K241725: the difference is 0.055, not this
            (
                "sensitivity",
                0.746,
                "aided conditions show a higher overall sensitivity (0.746) than unaided "
                "conditions (0.691), with a significant mean inc rease of 0.055.",
            ),
            # K221183
            (
                "sensitivity",
                94.74,
                "The sensitivity is 94.74% with a lower one-sided 97.5% confidence bound of "
                "85.63%, which is higher than the performance goal of 82%",
            ),
            # K230899
            (
                "sensitivity",
                94.53,
                "exceeded the success criteria with (AUC 98.94 95% CI (98.28 - 99.82)), "
                "Sensitivity 94.53 (90.42-97.24)",
            ),
            # K253796: what the improvement is measured against
            (
                "specificity",
                77.3,
                "demonstrating a statistically significant improvement over the average "
                "reader's specificity of 77.3% (p < 0.001)",
            ),
            # K241725
            (
                "sensitivity",
                0.444,
                "the aided sensitivity is quantified at 0.509, an increase from the unaided "
                "sensitivity of 0.444",
            ),
            # K251221
            (
                "sensitivity",
                99.2,
                "false positive reduction were met with the AI Pause algorithm independently "
                "achieving an episode-based relative sensitivity of 99.2%",
            ),
            # K232237
            (
                "sensitivity",
                85.0,
                "the difference in AUC was in Sensitivity: 85.0% (72.9%- 92.5%)",
            ),
            # K213357: a table cell, then the next one
            (
                "specificity",
                98.1,
                "Specificity: 98.1% The differences in technological characteristics",
            ),
            # K221592: a table row, read under "Difference in point estimate"
            (
                "sensitivity",
                0.91,
                "Difference in point estimate AUC 0.73 (0.66 - 0.79) 0.92 (0.89 - 0.95) 0.19 "
                "Sensitivity 0.68 (0.62 - 0.73) 0.91 (0.89 - 0.94) 0.23",
            ),
        ],
    )
    def test_a_measured_figure_near_a_comparison_is_kept(self, metric, value, quote):
        assert self._status(quote, value, metric) == "ok"

    @pytest.mark.parametrize(
        "quote",
        [  # Written for the test: superiority as a finding, then the figure itself.
            "demonstrated superiority to the predicate with a sensitivity of 92%",
            "The device was superior to the predicate; sensitivity was 92%.",
            "Sensitivity superiority was demonstrated with 92%",
            "There was no difference in sensitivity (92% in both groups)",
        ],
    )
    def test_a_superiority_claim_beside_a_figure_does_not_reject_it(self, quote):
        assert self._status(quote, 92.0) == "ok"

    @pytest.mark.parametrize(
        "quote",
        [  # Written for the test: the change is what the device detects, or another figure.
            "sensitivity for detecting a reduction in ejection fraction was 92%",
            "The sensitivity for LVEF decrease was 92%",
            "For lesions with reduction in flow the sensitivity was 92%",
            "an increase in specificity and a sensitivity of 92%",
            "demonstrated superiority in specificity and achieved a sensitivity of 92%",
        ],
    )
    def test_a_change_that_is_not_the_figure_does_not_reject_it(self, quote):
        assert self._status(quote, 92.0) == "ok"

    @pytest.mark.parametrize(
        ("value", "quote"),
        [  # The first two are the PR #30 review's; the rest are their near neighbours.
            (1.9, "change in sensitivity was 1.9%"),
            (5.0, "Sensitivity improved 5% compared with unaided reading"),
            (1.9, "The mean change in reader sensitivity was +1.9% (95% CI 0.2, 3.6)"),
            (1.9, "a 1.9% change in sensitivity"),
            (2.0, "change from baseline in sensitivity was 2%"),
            (3.0, "sensitivity showed a change of 3%"),
            (5.0, "Average sensitivity across readers decreased an average of 5%"),
            (5.0, "Reader sensitivity was significantly increased approximately 5%"),
        ],
    )
    def test_a_change_stated_without_by_is_rejected(self, value, quote):
        assert self._status(quote, value) == "is_difference"

    @pytest.mark.parametrize(
        "quote",
        [  # Written for the test: a change nearby, but the figure is the sensitivity.
            "After the software changes sensitivity was 92%",
            "There was no change in sensitivity (92% in both versions)",
            "sensitivity for detecting ST segment changes was 92%",
            "Sensitivity improved 88% to 92%",
            "Sensitivity improved 92% to 95%",
            "Sensitivity 92% Changes in the user interface are described below",
        ],
    )
    def test_a_measured_figure_near_a_change_is_kept(self, quote):
        assert self._status(quote, 92.0) == "ok"

    def test_a_label_naming_a_difference_is_enough(self):
        status = self._status("Sensitivity 5.0%", 5.0, label="difference in sensitivity")
        assert status == "is_difference"

    def test_a_value_quoted_on_the_other_scale_is_still_seen(self):
        assert self._status("sensitivity increased by 5%", 0.05) == "is_difference"

    def test_other_measures_are_left_alone(self):
        """Only sensitivity and specificity ship; a mean difference *is* a difference."""
        quote = "The mean difference was 1.5 mmHg"
        assert self._status(quote, 1.5, "mean_difference") == "ok"

    def test_it_is_the_only_recorded_figure_the_rule_rejects(self):
        """Over all 43 recorded answers."""
        numbers = [p.stem for p in sorted((LLM / "responses").glob("*.json"))]
        hits = {
            (n, m.candidate.value_number)
            for n in numbers
            for m in _metrics(n)
            if m.status == "is_difference"
        }
        assert hits == {("K250902", 0.151)}


class TestAQuoteNamingOnlyTheOtherMeasure:
    """Checks 4d.4: a label cannot vouch for a quote that is the other measure's row
    (PR #30 review; ADR 0026). The page text is K252284's results table (Summary p7).
    """

    PAGE = (
        "eMurmur Heart AI (2.2) eMurmur Heart AI (1.0) (predicate) "
        "Sensitivity 90.0% (78.8%-95.9%) 86.7% (74.9%-93.7%) "
        "Specificity 90.0% (78.8%-95.9%) 88.3% (76.8%-94.8%) "
        "Accuracy 90.0% (82.8%-94.5%) 87.5% (79.9%-92.6%)"
    )
    SENSITIVITY_ROW = "Sensitivity 90.0% (78.8%-95.9%) 86.7% (74.9%-93.7%)"
    SPECIFICITY_ROW = "Specificity 90.0% (78.8%-95.9%) 88.3% (76.8%-94.8%)"

    def _status(self, metric: str, quote: str, page: str | None = None, **kw) -> str:
        cand = C.Candidate(
            "metric",
            quote,
            metric=metric,
            label=metric.title(),
            value_number=kw.pop("value", 90.0),
            is_result=True,
            **kw,
        )
        (checked,) = C.check([cand], C.DocumentText([Page(7, page or self.PAGE)]))
        return checked.status

    def test_k252284_the_sensitivity_row_is_no_evidence_for_the_specificity(self):
        """The value happens to be right; the quote shown for it is not."""
        ci = {"ci_low": 78.8, "ci_high": 95.9, "ci_sided": "two"}
        assert self._status("specificity", self.SENSITIVITY_ROW, **ci) == "other_measure_quoted"

    def test_and_the_other_way_round(self):
        assert self._status("sensitivity", self.SPECIFICITY_ROW) == "other_measure_quoted"

    def test_each_row_is_evidence_for_its_own_measure(self):
        assert self._status("sensitivity", self.SENSITIVITY_ROW) == "ok"
        assert self._status("specificity", self.SPECIFICITY_ROW) == "ok"

    @pytest.mark.parametrize(
        "quote",
        [
            "Sensitivity and specificity were both 90.0%",  # names both
            "90.0% (78.8%-95.9%)",  # names neither: the label is enough, as before
            "Sensitivity 92.0%, Sp 90.0%",  # the right one, abbreviated
            "Sensitivity 92.0%, true negative rate 90.0%",
        ],
    )
    def test_a_quote_that_does_not_contradict_the_label_is_kept(self, quote):
        assert self._status("specificity", quote, page=quote) == "ok"

    def test_other_measures_are_left_alone(self):
        """A PPV beside a sensitivity is `measure_not_named`'s business."""
        quote = "Sensitivity 90.0% at this threshold"
        assert self._status("ppv", quote, page=quote) == "ok"

    def test_no_recorded_answer_is_affected(self):
        numbers = [p.stem for p in sorted((LLM / "responses").glob("*.json"))]
        assert not [n for n in numbers for m in _metrics(n) if m.status == "other_measure_quoted"]
