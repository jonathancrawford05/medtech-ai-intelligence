"""Critical illness definitions and the judgements that cite them (ADR 0033)."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from registry.config.settings import Settings
from registry.schemas import CI_CONDITIONS
from registry.transform import critical_illness as ci

# The MASAI case: one mammography tool, two opposite answers under the same definition.
INVASIVE = {
    "submission_number": "K260714",
    "condition": "cancer",
    "relevant": True,
    "ci_mechanism": "finds_disease",
    "used_in": "screening",
    "definition_part": "Invasive cancer",
    "evidence_quote": "reading and reporting aid for physicians interpreting screening mammograms",
    "source_url": "https://www.accessdata.fda.gov/cdrh_docs/pdf26/K260714.pdf",
    "review": "unreviewed",
}
IN_SITU = INVASIVE | {"ci_mechanism": "finds_precursor", "definition_part": "Cancer in situ"}
REFUSED = {
    k: v for k, v in INVASIVE.items() if k not in ("ci_mechanism", "used_in", "definition_part")
} | {"relevant": False, "notes": "Plans treatment of a cancer that is already diagnosed."}
SIGNED = {"review": "confirmed", "reviewer": "J. Doe", "reviewed_on": "2027-01-01"}


def _load(tmp_path, *entries):
    path = tmp_path / "critical_illness_seed.yaml"
    path.write_text(yaml.safe_dump({"version": 1, "judgements": list(entries)}))
    return ci.load(Settings(config_dir=tmp_path))


class TestJudgements:
    def test_two_mechanisms_for_one_device_and_condition_are_both_kept(self, tmp_path):
        rows = _load(tmp_path, INVASIVE, IN_SITU)
        assert [r.ci_mechanism for r in rows] == ["finds_disease", "finds_precursor"]

    def test_one_device_may_have_several_conditions(self, tmp_path):
        rows = _load(tmp_path, INVASIVE, INVASIVE | {"condition": "aorta"})
        assert [r.condition for r in rows] == ["cancer", "aorta"]

    def test_the_same_judgement_twice_is_refused(self, tmp_path):
        again = INVASIVE | {"submission_number": "k260714", "used_in": "diagnosed"}
        with pytest.raises(ValueError, match="K260714 / cancer / finds_disease is there twice"):
            _load(tmp_path, INVASIVE, again)

    @pytest.mark.parametrize("entries", [(INVASIVE, REFUSED), (REFUSED, INVASIVE)])
    def test_relevant_and_not_relevant_at_once_is_refused(self, tmp_path, entries):
        with pytest.raises(ValueError, match="both relevant and not relevant"):
            _load(tmp_path, *entries)

    def test_a_refusal_is_recorded_once(self, tmp_path):
        (row,) = _load(tmp_path, REFUSED)
        assert (row.relevant, row.ci_mechanism) == (False, None)
        with pytest.raises(ValueError, match="not relevant is there twice"):
            _load(tmp_path, REFUSED, REFUSED)

    @pytest.mark.parametrize(
        "change",
        [
            {"condition": "gout"},
            {"ci_mechanism": "raises_claims"},
            {"used_in": "anywhere"},
            {"relevant": "maybe"},
            {"relevant": None},
            {"source_url": "K260714.pdf"},
            {"expected_claims": "more"},
            {"review": "done"},
        ],
    )
    def test_an_unknown_value_or_field_is_refused(self, tmp_path, change):
        with pytest.raises(ValueError, match=f"entry 1: (?s:.*){next(iter(change))}"):
            _load(tmp_path, INVASIVE | change)

    @pytest.mark.parametrize("field", list(INVASIVE))
    def test_a_relevant_entry_needs_every_field(self, tmp_path, field):
        entry = {k: v for k, v in INVASIVE.items() if k != field}
        with pytest.raises(ValueError, match=field):
            _load(tmp_path, entry)

    @pytest.mark.parametrize("field", ["ci_mechanism", "used_in", "definition_part"])
    def test_a_refusal_names_no_mechanism(self, tmp_path, field):
        with pytest.raises(ValueError, match="not relevant has no"):
            _load(tmp_path, REFUSED | {field: INVASIVE[field]})

    def test_a_refusal_says_why(self, tmp_path):
        with pytest.raises(ValueError, match="say why"):
            _load(tmp_path, {k: v for k, v in REFUSED.items() if k != "notes"})

    def test_a_confirmed_entry_names_its_reviewer(self, tmp_path):
        (row,) = _load(tmp_path, INVASIVE | SIGNED)
        assert (row.review, row.reviewer) == ("confirmed", "J. Doe")
        for missing in ("reviewer", "reviewed_on"):
            unsigned = {k: v for k, v in SIGNED.items() if k != missing}
            with pytest.raises(ValueError, match="needs a reviewer"):
                _load(tmp_path, INVASIVE | unsigned)

    def test_a_draft_names_no_reviewer(self, tmp_path):
        with pytest.raises(ValueError, match="unreviewed entry has no reviewer"):
            _load(tmp_path, INVASIVE | {"reviewer": "J. Doe"})

    def test_a_missing_file_is_not_an_empty_one(self, tmp_path):
        with pytest.raises(ValueError, match="missing"):
            ci.load(Settings(config_dir=tmp_path))


class TestDefinitions:
    def _load(self, tmp_path, entries):
        path = tmp_path / "critical_illness_definitions.yaml"
        path.write_text(yaml.safe_dump({"version": 1, "definitions": entries}))
        return ci.load_definitions(Settings(config_dir=tmp_path))

    @pytest.fixture
    def entries(self):
        return yaml.safe_load(Settings().critical_illness_definitions_path.read_text())[
            "definitions"
        ]

    def test_every_condition_has_both_sources(self):
        found = ci.load_definitions(Settings())
        assert set(found) == set(CI_CONDITIONS)
        assert {frozenset(by_source) for by_source in found.values()} == {
            frozenset({"abi", "clhia"})
        }

    def test_a_missing_source_is_refused(self, tmp_path, entries):
        with pytest.raises(ValueError, match="aorta has no definition from clhia"):
            self._load(tmp_path, entries[:-1])

    def test_a_repeated_definition_is_refused(self, tmp_path, entries):
        with pytest.raises(ValueError, match="cancer / abi is there twice"):
            self._load(tmp_path, [*entries, entries[0]])

    def test_an_unknown_condition_is_refused(self, tmp_path, entries):
        with pytest.raises(ValueError, match="condition"):
            self._load(tmp_path, [*entries, entries[0] | {"condition": "gout"}])


def test_the_committed_seed_loads():
    settings = Settings()
    assert settings.critical_illness_seed_path == Path(
        settings.config_dir, "critical_illness_seed.yaml"
    )
    ci.load(settings)
