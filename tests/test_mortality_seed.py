"""Load the hand-curated mortality seed into EvidenceRecords (ADR 0007/0014).

The seed is the registry's most consequential data: it is the only field that is
a judgement rather than an FDA-published fact. So the loader's job is less about
parsing than about refusing to accept a judgement whose provenance is missing or
misstated.
"""

from __future__ import annotations

import pytest

from registry.config.settings import Settings
from registry.transform import mortality_seed


@pytest.fixture
def seed_path(fixtures_dir):
    return fixtures_dir / "mortality_seed_sample.yaml"


@pytest.fixture
def settings(seed_path):
    return Settings(config_dir=seed_path.parent, mortality_seed_filename=seed_path.name)


class TestLoad:
    def test_builds_one_evidence_record_per_reviewed_device(self, settings):
        records = mortality_seed.load(settings)
        assert {r.submission_number for r in records} == {"K243456", "K111111", "P130020/S005"}

    def test_carries_the_confirmed_flag_and_its_provenance(self, settings):
        by_id = {r.submission_number: r for r in mortality_seed.load(settings)}
        assert by_id["K243456"].mortality_confirmed_flag is True
        assert by_id["K243456"].mortality_review_method == "llm_assisted"
        assert "perivascular" in by_id["K243456"].intended_use_text

    def test_carries_the_relevance_type_of_a_confirmed_device_only(self, settings):
        by_id = {r.submission_number: r for r in mortality_seed.load(settings)}
        assert by_id["K243456"].mortality_relevance_type == "event_prediction"
        assert by_id["K111111"].mortality_relevance_type is None

    def test_a_negative_judgement_is_recorded_not_dropped(self, settings):
        """ "Reviewed and judged not relevant" is a different, more useful claim
        than silence, and the mart must be able to tell them apart."""
        by_id = {r.submission_number: r for r in mortality_seed.load(settings)}
        assert by_id["K111111"].mortality_confirmed_flag is False

    def test_a_pma_supplement_keeps_its_whole_key(self, settings):
        by_id = {r.submission_number: r for r in mortality_seed.load(settings)}
        assert by_id["P130020/S005"].mortality_review_method == "human"

    def test_the_keyword_stage_runs_over_the_curated_text(self, settings):
        """Stage 1 is deterministic and always populated (ADR 0007). Running it
        here means a curator's judgement can be compared against it -- a
        `confirmed=True` with no keyword hit is the interesting case to look at."""
        by_id = {r.submission_number: r for r in mortality_seed.load(settings)}
        assert by_id["K243456"].mortality_keyword_flag is True
        assert by_id["K111111"].mortality_keyword_flag is False

    def test_a_missing_seed_file_is_empty_not_an_error(self, tmp_path):
        """The mart must build before anyone has curated anything."""
        assert mortality_seed.load(Settings(config_dir=tmp_path)) == []


class TestRefusesUnprovenancedJudgements:
    """ADR 0007 rule 1: a confirmation with no provenance is invalid data, not a
    warning. These are the cases that would quietly corrupt the registry's only
    judgement column, so the loader raises rather than skips."""

    def _write(self, tmp_path, entry: str):
        p = tmp_path / "mortality_seed.yaml"
        p.write_text("version: 1\nreviewed:\n" + entry)
        return Settings(config_dir=tmp_path)

    def test_a_confirmation_without_a_review_method_is_rejected(self, tmp_path):
        settings = self._write(
            tmp_path,
            "  - submission_number: K1\n"
            "    mortality_confirmed: true\n"
            "    intended_use_text: Predicts cardiac mortality.\n"
            "    intended_use_source: https://example.test/K1\n",
        )
        with pytest.raises(ValueError, match="review_method"):
            mortality_seed.load(settings)

    def test_an_unknown_review_method_is_rejected(self, tmp_path):
        settings = self._write(
            tmp_path,
            "  - submission_number: K1\n"
            "    mortality_confirmed: true\n"
            "    review_method: vibes\n"
            "    intended_use_text: Predicts cardiac mortality.\n"
            "    intended_use_source: https://example.test/K1\n",
        )
        with pytest.raises(ValueError, match="review_method"):
            mortality_seed.load(settings)

    def test_a_judgement_without_its_evidence_is_rejected(self, tmp_path):
        """`intended_use_text` is the evidence the judgement was made from. A
        confirmation with no text behind it cannot be audited by anyone."""
        settings = self._write(
            tmp_path,
            "  - submission_number: K1\n"
            "    mortality_confirmed: true\n"
            "    review_method: human\n"
            "    intended_use_source: https://example.test/K1\n",
        )
        with pytest.raises(ValueError, match="intended_use_text"):
            mortality_seed.load(settings)

    def test_a_judgement_without_a_checkable_source_is_rejected(self, tmp_path):
        settings = self._write(
            tmp_path,
            "  - submission_number: K1\n"
            "    mortality_confirmed: true\n"
            "    review_method: human\n"
            "    intended_use_text: Predicts cardiac mortality.\n",
        )
        with pytest.raises(ValueError, match="intended_use_source"):
            mortality_seed.load(settings)

    def test_a_duplicate_submission_is_rejected(self, tmp_path):
        """Two judgements for one device means one of them silently loses."""
        entry = (
            "  - submission_number: K1\n"
            "    mortality_confirmed: true\n"
            "    relevance_type: event_prediction\n"
            "    review_method: human\n"
            "    intended_use_text: Predicts cardiac mortality.\n"
            "    intended_use_source: https://example.test/K1\n"
        )
        with pytest.raises(ValueError, match="reviewed twice"):
            mortality_seed.load(self._write(tmp_path, entry + entry))

    @pytest.mark.parametrize(
        ("confirmed", "type_line"),
        [
            ("true", ""),  # confirmed, but not how
            ("true", "    relevance_type: diagnosis\n"),  # not one of the three
            ("false", "    relevance_type: risk_marker\n"),  # a type on a negative
        ],
    )
    def test_a_relevance_type_that_does_not_fit_the_judgement_is_rejected(
        self, tmp_path, confirmed, type_line
    ):
        """ADR 0024. The message names the device, so a hand edit is easy to fix."""
        settings = self._write(
            tmp_path,
            "  - submission_number: K1\n"
            f"    mortality_confirmed: {confirmed}\n"
            f"{type_line}"
            "    review_method: human\n"
            "    intended_use_text: Predicts cardiac mortality.\n"
            "    intended_use_source: https://example.test/K1\n",
        )
        with pytest.raises(ValueError, match=r"'K1'.*relevance_type"):
            mortality_seed.load(settings)


class TestCommittedSeed:
    """The *real* committed seed (config/mortality_seed.yaml), not the fixture.

    A malformed hand-edit to the curated seed otherwise surfaces only at
    ``build-mart`` time; this pins it in the fast (non-spark) suite. The counts are
    a canary -- update them deliberately when the curation itself changes.
    """

    def test_the_committed_seed_loads_and_every_judgement_is_auditable(self):
        # Settings() with its default config_dir resolves to the repo's config/.
        records = mortality_seed.load(Settings())

        # It loads at all: the loader raises on malformed data (ADR 0014 Decision 5).
        assert len(records) == 180
        assert sum(1 for r in records if r.mortality_confirmed_flag is True) == 52

        # ADR 0007: every judgement carries auditable provenance.
        for r in records:
            assert r.mortality_review_method in {"human", "llm_assisted"}
            assert r.intended_use_text.strip()
            assert (r.intended_use_source or "").strip()

        # One judgement per device (the loader enforces this; pin it here too).
        subs = [r.submission_number for r in records]
        assert len(subs) == len(set(subs))

    def test_every_confirmed_device_has_its_relevance_type(self):
        """Findings 0027, 0029, 0030, 0031 and 0032 give the reason for each. Change one deliberately."""
        types = {
            r.submission_number: r.mortality_relevance_type
            for r in mortality_seed.load(Settings())
            if r.mortality_confirmed_flag
        }
        assert types == {
            "K172959": "event_prediction",  # Rothman Index
            "K183370": "event_prediction",  # Rothman Index, mobile
            "K183646": "event_prediction",  # Acumen HPI
            "K200717": "event_prediction",  # CLEWICU
            "K212219": "event_prediction",  # AHI System: detects now, and predicts
            "K231038": "event_prediction",  # Global Hypoperfusion Index
            "K233216": "event_prediction",  # CLEWICU, updated
            "K233249": "event_prediction",  # APPRAISE-HRI
            "K233253": "event_prediction",  # eCART
            "K260008": "event_prediction",  # Epic Deterioration Index Version 2
            "K242967": "acute_event_detection",  # Loss of Pulse Detection
            "K213857": "risk_marker",  # HeartFlow Analysis
            "K250902": "risk_marker",  # HeartFlow Analysis
            "K253770": "risk_marker",  # CardIQ Suite
            "K261210": "risk_marker",  # Cleerly Plaque
            "K172983": "risk_marker",  # HealthCCS
            "K210085": "risk_marker",  # HealthCCSng
            "K241440": "risk_marker",  # HealthCCSng
            "K231631": "risk_marker",  # BriefCase-Quantification
            "K233211": "risk_marker",  # AVIEW CAC
            "K243696": "risk_marker",  # AVIEW CAC
            "K213725": "risk_marker",  # CardIQ Suite
            "K233731": "risk_marker",  # CardIQ Suite
            "K243672": "risk_marker",  # CardIQ Suite
            "K242781": "risk_marker",  # cvi42 Software Application
            "K251027": "risk_marker",  # cvi42 Coronary Plaque
            "K243038": "risk_marker",  # Salix Central
            "K251837": "risk_marker",  # Salix Coronary Plaque
            "K190868": "risk_marker",  # Cleerly Labs
            "K202280": "risk_marker",  # Cleerly Labs v2.0
            "K242338": "risk_marker",  # Cleerly LABS (v2.0)
            "K212758": "risk_marker",  # Autoplaque
            "K242240": "risk_marker",  # CaRi-Plaque
            "K251656": "risk_marker",  # Careverse CoronaryDoc
            "K260497": "risk_marker",  # DEEPVESSEL Plaque
            "K183268": "risk_marker",  # AI-Rad Companion (Cardiovascular)
            "K222360": "risk_marker",  # AI-Rad Companion (Cardiovascular)
            "K192763": "risk_marker",  # syngo.CT CaScoring
            "K201034": "risk_marker",  # syngo.CT CaScoring
            "K221219": "risk_marker",  # syngo.CT CaScoring
            "K200714": "risk_marker",  # AVIEW
            "K214036": "risk_marker",  # AVIEW
            "K243689": "risk_marker",  # AVIEW
            "K230223": "risk_marker",  # iCAC Device
            "K240369": "risk_marker",  # CAC (gated) Algorithm
            "K260166": "risk_marker",  # Bunkerhill Contrast CAC
            "K242188": "risk_marker",  # ClearRead CT CAC
            "K252029": "risk_marker",  # AI-CVD
            "K252217": "risk_marker",  # CT VScore+
            "K260879": "risk_marker",  # 4DM
            "K201710": "risk_marker",  # AVIEW LCS
            "K230112": "risk_marker",  # Imbio CAC Software
        }

    def test_plaque_tools_that_measure_no_coronary_plaque_are_negatives(self):
        """ADR 0027: TeraRecon hands a mask to another system, which does the scoring;
        uOmnispace.CT never says its plaque or calcium is coronary."""
        judged = {r.submission_number: r for r in mortality_seed.load(Settings())}
        assert judged["K250288"].mortality_confirmed_flag is False
        assert judged["K233209"].mortality_confirmed_flag is False

    @pytest.mark.parametrize("submission", ["K213998", "K223311", "K250330", "K254189"])
    def test_calcium_scoring_that_never_says_coronary_is_a_negative(self, submission):
        """ADR 0027 rule 2 (finding 0031), and stage 1 agrees: no lead either."""
        judged = {r.submission_number: r for r in mortality_seed.load(Settings())}
        assert "calcium scoring" in judged[submission].intended_use_text.lower()
        assert judged[submission].mortality_confirmed_flag is False
        assert judged[submission].mortality_keyword_flag is False


class TestStage1KeywordCoverage:
    """Stage 1 is a cheap, recall-oriented lead flag (ADR 0007), widened from the
    curation evidence in findings/0012 and 0014: 8 of the 11 confirmed devices used
    mortality-relevant language stage 1 did not recognise. It is still never the
    mart filter (ADR 0014) -- widening it only shrinks the keyword_disagrees gap."""

    @pytest.mark.parametrize(
        "text",
        [
            "likelihood of future hemodynamic instability",  # CLEWICU / AHI
            "likelihood of future hypotensive events",  # Acumen HPI
            "the Global Hypoperfusion Index",  # Edwards GHI
            "identify loss of pulse events",  # Loss of Pulse Detection
            "screen U.S. Service members for hemorrhage risk",  # APPRAISE-HRI
            "early warning for impending patient deterioration",  # eCART
            "plaque identification and characterization",  # HeartFlow
        ],
    )
    def test_flags_the_evidence_backed_phrasings(self, text):
        assert mortality_seed.keyword_flag(text) is True

    @pytest.mark.parametrize(
        "text",
        [
            "assessment of arrhythmias using ECG data",  # rhythm detection, not risk
            "an electronic stethoscope for auscultation",  # heart sounds
            "non-invasive spot measurement of pulse rate",  # vitals -- not "loss of pulse"
        ],
    )
    def test_does_not_flag_routine_diagnostic_or_monitoring_text(self, text):
        assert mortality_seed.keyword_flag(text) is False

    @pytest.mark.parametrize(
        "text",
        [
            # Synthetic, in the shape of the 44 intracranial-hemorrhage triage and
            # ASPECTS tools finding 0022 found the bare term flagging: they detect a
            # bleed, they do not stratify mortality risk.
            "analyze non-contrast CT images for findings suggestive of intracranial hemorrhage",
            "flag cases with suspected acute subdural haemorrhage for prioritisation",
            "not intended for patients with hemorrhagic stroke",
            "detection of hemorrhages in the brain parenchyma",
        ],
    )
    def test_bleed_detection_is_not_hemorrhage_risk(self, text):
        assert mortality_seed.keyword_flag(text) is False

    @pytest.mark.parametrize(
        "text",
        [
            "screen U.S. Service members for hemorrhage risk",  # APPRAISE-HRI, verbatim
            "estimates the risk of hemorrhage after surgery",
            "patients at risk for haemorrhage",
        ],
    )
    def test_hemorrhage_in_a_risk_frame_still_flags(self, text):
        assert mortality_seed.keyword_flag(text) is True

    @pytest.mark.parametrize(
        "text",
        [
            # Verbatim, from silver_intended_use (finding 0031).
            "estimating presence and quantity of coronary artery calcium",  # K230223
            "estimating quantity of coronary artery calcification",  # K260166
            "Assessment of Cardiac Coronary Calcium with CT Imaging",  # K260879
            "evaluating and documenting calcified coronary lesions",  # K221219
            "evaluation of calcified lesions of the coronary arteries",  # K252217
            "Quantification of the total calcium volume in the coronary arteries",  # K183268
            "then extracts calcium on coronary artery",  # K200714
            "quantifying calcifications (calcium scoring) in the coronary arteries",  # K191585
            "Based on the calcium score provides CAC risk based on age and gender",  # K214036
            "coronary\nartery\ncalcium",  # stored statements keep the PDF's line breaks
            # Not in any stored statement yet: natural wordings from the PR #33 review.
            "calcification in the left main coronary artery",
            "calcification of the left and right coronary arteries",
            "coronary artery and aortic calcification",
            "coronary and aortic calcification",
            "coronary vessel calcification",
        ],
    )
    def test_flags_coronary_calcium(self, text):
        assert mortality_seed.keyword_flag(text) is True

    @pytest.mark.parametrize(
        "text",
        [
            # Verbatim, from silver_intended_use (finding 0031).
            "masses, architectural distortions and asymmetries) and calcifications",  # breast
            "presence or absence of breast arterial calcifications",  # K254131
            "estimating quantity of aortic valve calcification",  # K243229
            "estimating quantity of mitral annulus calcification",  # K250662
            "Aortic calcification or Dilated aorta",  # K213353
            "CT images with only calcified nodules",  # K202300
            "access of calcified canals",  # K232148, dental
            "functional characteristics viewing, and calcium scoring",  # K254189
            # Synthetic: calcium elsewhere, beside a mention of the coronaries.
            "aortic valve calcification and coronary arteries",
            "measures the coronary arteries and valve calcification",
            "calcification in the left ventricle and coronary arteries",
            "assesses the coronary vessels and aortic calcification",
        ],
    )
    def test_does_not_flag_calcium_outside_the_coronaries(self, text):
        assert mortality_seed.keyword_flag(text) is False

    def test_hits_are_reported_on_one_line(self):
        assert mortality_seed.keyword_hits("calcified\n  coronary lesions") == [
            "calcified coronary"
        ]

    def test_the_original_terms_still_match(self):
        assert mortality_seed.keyword_flag("aggregate statistical mortality risk") is True
        assert mortality_seed.keyword_flag("risk of a major adverse cardiac event") is True
