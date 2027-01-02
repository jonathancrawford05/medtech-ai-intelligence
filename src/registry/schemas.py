"""Pydantic models and their generated Spark ``StructType`` mirrors.

Every model here has a matching Spark schema so ingestion writes land in typed
Delta tables. The mirrors are *generated* from the Pydantic models rather than
hand-written beside them -- two hand-maintained copies of the same schema drift
apart, and ``tests/test_schemas.py`` enforces field-for-field parity.
"""

from __future__ import annotations

import datetime as dt
import types
import typing as t

from pydantic import BaseModel, Field, field_validator, model_validator
from pyspark.sql.types import (
    ArrayType,
    BooleanType,
    DataType,
    DateType,
    DoubleType,
    LongType,
    StringType,
    StructField,
    StructType,
    TimestampType,
)

Pathway = t.Literal["510k", "de_novo", "pma"]
DeviceClass = t.Literal["I", "II", "III", "unclassified"]
ReviewMethod = t.Literal["human", "llm_assisted"]
# How a confirmed device bears on mortality/MACE (ADR 0024), strongest claim first.
RelevanceType = t.Literal[
    "event_prediction",  # a likelihood or risk of death, deterioration or an acute event
    "acute_event_detection",  # says an acute life-threatening event is happening now
    "risk_marker",  # measures coronary plaque or calcium, outcome claim or not
]
Movement = t.Literal["added", "changed", "removed"]
# How much of a 510(k) Summary has a text layer (finding 0011's per-page rule).
TextClass = t.Literal["text", "mixed", "image"]
# One page, read at extraction time (ADR 0022): `garbled` has characters but no words.
PageTextClass = t.Literal["text", "garbled", "image"]
# How a predicate number was found in a Summary (ADR 0019), strongest first.
PredicateMethod = t.Literal["table", "section", "sentence"]
# Why one predicate was chosen as primary: the Summary says so ("is the primary
# predicate"), it is the first under a predicate label, or the first in a sentence.
PrimaryPredicateBasis = t.Literal["stated_primary", "first_in_section", "first_in_sentence"]
CybersecurityBasis = t.Literal["mention", "negated", "no_mention", "no_text"]
# Where `has_pccp` came from (finding 0019, ADR 0019).
PccpMethod = t.Literal[
    "clearance_letter",  # the FDA letter's "review and clearance of your PCCP" -> True
    "correction_letter",  # an FDA letter: the SE letter "inadvertently indicated" one -> False
    "summary_statement",  # a Summary-body mention, not negated or inherited -> True
    "summary_inherited",  # "PCCP (cleared as part of K…)": an earlier clearance's plan -> False
    "summary_negation",  # "No Predetermined Change Control Plan is included" -> False
    "no_mention",  # readable text, no PCCP anywhere -> False
    "no_text",  # no readable page at all -> None
]
# Where a device's intended-use text came from (ADR 0021), in precedence order.
IntendedUseBasis = t.Literal[
    "form_3881",  # the FDA 3881 Indications-for-Use form page(s)
    "form_estar",  # the eSTAR form's "Please provide your Indications for Use below."
    "summary_section",  # the Summary's "Indications for Use" / "Intended Use" section
    "not_found",  # readable form or Summary pages, no statement found -> text None
    "no_text",  # no readable form or Summary page at all -> text None
]

# LLM-assisted extraction (ADR 0022). One model call's outcome per document.
LlmResponseStatus = t.Literal[
    "ok",
    "skipped_output_cap",  # hit num_predict on both attempts
    "skipped_invalid",  # not JSON / not the schema on both attempts
    "skipped_error",  # the server failed on both attempts
    "skipped_no_pages",  # every located page garbled or empty: never sent
]
EvidenceField = t.Literal[
    "metric",
    "performance_reported",
    "study_design",
    "sample_size",
    "multi_site",
    "demographics_disclosed",
    "clinical_endpoint",
]
# The deterministic checks' verdict on one value (`llm_extraction.checks`).
CheckStatus = t.Literal[
    "ok",  # accept
    "ok_loose",  # accept
    "absent",  # accept: performance_reported=false with no metrics
    "ok_gapped",  # accept, flagged for review
    "ok_numbers",  # accept, flagged for review
    "ok_rescaled",  # accept, flagged for review
    "quote_not_found",  # reject
    "value_not_in_quote",  # reject
    "no_quote",  # reject
    "not_a_result",  # reject
    "ci_inconsistent",  # reject
    "zero_triple",  # reject
    "measure_not_named",  # reject
    "is_difference",  # reject
    "other_measure_quoted",  # reject
    "duplicate",  # dropped
]

# How one device's sensitivity / specificity was chosen from its accepted figures
# (ADR 0023): the only one, the one overall figure, or the first of several.
PerformanceBasis = t.Literal["single", "overall", "first_of_several"]

# Recalls and adverse events (ADR 0028).
SafetySource = t.Literal["recall", "enforcement", "event"]
# Which number tied a record to the device.
SafetyLinkMethod = t.Literal[
    "k_number",  # the device's own K or DEN number
    "pma_number",  # the device's own PMA number, supplement included
    "pma_base",  # the same PMA, but another supplement or none stated: a person decides
]
# "rejected" is only ever a person's decision (ADR 0030); the rule never says it.
SafetyLinkStatus = t.Literal["accepted", "needs_review", "rejected"]
RecallClass = t.Literal["I", "II", "III"]
# "none_found" says only that the search found nothing. It never means "safe".
SafetyStatus = t.Literal[
    "not_checked", "none_found", "rejected_only", "needs_review_only", "linked"
]

# The live lead categories (ADR 0016; `pccp` added by ADR 0020 once the document
# pass populated `has_pccp`). Foundation-model clearances are deliberately absent:
# no current source populates them (see `registry.mart.leads.DEFERRED_CATEGORIES`),
# and a category nothing can fill would read as "none found", not "not measured".
# Does the score predict an outcome, or does using the device change one? (ADR 0031)
OutcomeQuestion = t.Literal["predicts_outcome", "use_changes_outcome"]
# Was the version studied the one cleared under this submission number?
OutcomeVersionMatch = t.Literal["same", "earlier", "not_stated"]
# Strongest first, for whether use changes outcomes. A review pools other studies, so it is
# counted apart and never ranked.
OutcomeDesign = t.Literal[
    "randomised_trial", "regression_discontinuity", "before_after", "cohort", "systematic_review"
]
OUTCOME_DESIGNS: tuple[str, ...] = t.get_args(OutcomeDesign)
OutcomeCheckedAgainst = t.Literal["full_text", "abstract"]
OutcomeReview = t.Literal["unreviewed", "confirmed"]
NONE_RECORDED = "none recorded"  # never "no effect"

# Critical illness (ADR 0033). What each condition's definitions turn on is in
# `config/critical_illness_definitions.yaml`.
CiCondition = t.Literal[
    "cancer", "heart_attack", "stroke", "coronary_bypass", "heart_valve", "aorta"
]
CI_CONDITIONS: tuple[str, ...] = t.get_args(CiCondition)
CiSource = t.Literal["abi", "clhia"]
CiMechanism = t.Literal[
    "finds_disease", "supplies_evidence", "sets_severity", "steers_treatment", "finds_precursor"
]
CiUsedIn = t.Literal["screening", "symptomatic", "diagnosed", "inpatient"]
CiReview = t.Literal["unreviewed", "confirmed"]

LEAD_CATEGORIES = (
    "new_submission",
    "cardiometabolic",
    "mortality_language",
    "life_sustaining",
    "pccp",
)

_SCALARS: dict[type, DataType] = {
    str: StringType(),
    bool: BooleanType(),
    int: LongType(),
    float: DoubleType(),
    dt.date: DateType(),
    dt.datetime: TimestampType(),
}


def _unwrap_optional(annotation: t.Any) -> tuple[t.Any, bool]:
    """Split ``X | None`` into ``(X, nullable)``."""
    origin = t.get_origin(annotation)
    if origin in (t.Union, types.UnionType):
        args = [a for a in t.get_args(annotation) if a is not type(None)]
        if len(args) == 1:
            return args[0], True
        raise TypeError(f"Unsupported union annotation: {annotation!r}")
    return annotation, False


def _spark_type(annotation: t.Any) -> DataType:
    """Map a Python annotation to a Spark ``DataType``."""
    inner, _ = _unwrap_optional(annotation)
    origin = t.get_origin(inner)

    # Literal["510k", ...] is a constrained string as far as Spark is concerned.
    if origin is t.Literal:
        if not all(isinstance(a, str) for a in t.get_args(inner)):
            raise TypeError(f"Unsupported non-string Literal: {inner!r}")
        return StringType()

    if origin in (list, t.List):  # noqa: UP006 - matching typing.List too
        (elem,) = t.get_args(inner)
        return ArrayType(_spark_type(elem), containsNull=False)

    if inner in _SCALARS:
        return _SCALARS[inner]

    raise TypeError(f"Unsupported annotation for Spark schema generation: {inner!r}")


def spark_schema_for(model: type[BaseModel]) -> StructType:
    """Generate the Spark ``StructType`` mirroring ``model``.

    Field order matches declaration order, and a field is nullable exactly when
    its annotation admits ``None``.
    """
    fields = []
    for name, info in model.model_fields.items():
        annotation = info.annotation
        _, nullable = _unwrap_optional(annotation)
        fields.append(StructField(name, _spark_type(annotation), nullable=nullable))
    return StructType(fields)


def _non_blank(value: str) -> str:
    if not value or not value.strip():
        raise ValueError("value must not be blank")
    return value.strip()


# ---------------------------------------------------------------------------
# Bronze
# ---------------------------------------------------------------------------


class BronzeFdaAiListRecord(BaseModel):
    """One row of the FDA AI-enabled device list, as pulled.

    Deliberately loose: bronze preserves what the source said, including rows we
    cannot yet parse. Cleaning happens on the way to silver.
    """

    submission_number: str
    device_name: str | None = None
    applicant_raw: str | None = None
    decision_date_raw: str | None = None
    panel_raw: str | None = None
    product_code: str | None = None
    source_url: str | None = None
    # Provenance: which pull this row came from, and what the source looked like.
    ingested_at: dt.datetime
    source_snapshot_id: str


class BronzeSummaryDocumentRecord(BaseModel):
    """One fetch of one 510(k) Summary PDF, as text (ADR 0018).

    Append-only like every bronze table: a re-fetch whose bytes changed is a new
    row, never an update, and a miss is recorded too. One row per document; the
    per-page text sits in parallel arrays (``page_texts[i]`` is page ``i + 1``) whose
    lengths the validator ties to ``page_count``. Bronze stores the extracted text,
    not the PDF bytes; parsing *meaning* out of that text is silver's job (4B).
    """

    submission_number: str
    url: str  # the URL that served the PDF, or the last one tried on a miss
    urls_tried: list[str]
    http_status: int
    content_type: str | None = None
    # Of the PDF bytes. None exactly when no PDF was obtained.
    content_sha256: str | None = None
    byte_count: int | None = None
    page_count: int = Field(ge=0)
    page_texts: list[str]
    page_char_counts: list[int]  # non-whitespace characters per page
    text_class: TextClass | None = None  # None = no pages could be read
    extractor: str | None = None  # library and version that produced page_texts
    extraction_error: str | None = None
    fetched_at: dt.datetime
    # Provenance, stamped like bronze_fda_ai_list: when the row was written, and
    # the content hash of what the source served (the PDF's sha256, first 16 hex).
    ingested_at: dt.datetime
    source_snapshot_id: str | None = None

    @field_validator("submission_number", mode="before")
    @classmethod
    def _upper_strip(cls, v: t.Any) -> t.Any:
        return _non_blank(v).upper() if isinstance(v, str) else v

    @model_validator(mode="after")
    def _consistent(self) -> BronzeSummaryDocumentRecord:
        if not (len(self.page_texts) == len(self.page_char_counts) == self.page_count):
            raise ValueError(
                f"page arrays disagree with page_count={self.page_count}: "
                f"{len(self.page_texts)} texts, {len(self.page_char_counts)} counts"
            )
        if self.text_class is not None and self.content_sha256 is None:
            raise ValueError("text_class describes a document; it needs content_sha256")
        return self


class BronzeLlmResponseRecord(BaseModel):
    """One model call about one document, verbatim (`bronze_llm_responses`; ADR 0022).

    Append-only like every bronze table. The model's raw ``content`` is stored, not
    the parsed values: the calls are the expensive input (~2 minutes a document on
    the Mac), so silver re-scores them offline whenever a check changes. A skipped
    document is a row too, so a run's coverage is auditable. Provenance on every row:
    the full model digest, the prompt version, the options and the run id.
    """

    run_id: str
    submission_number: str
    # Which bronze fetch's text was sent, and which of its pages.
    source_content_sha256: str
    pages_sent: list[int] = Field(default_factory=list)
    pages_garbled: list[int] = Field(default_factory=list)  # dropped before the call
    pages_trimmed: list[int] = Field(default_factory=list)  # dropped for length
    model: str
    model_digest: str | None = None  # None only when nothing was sent
    prompt_version: str
    options_json: str  # temperature, seed, num_ctx, num_predict, think
    status: LlmResponseStatus
    attempts: int = Field(ge=0)
    content: str | None = None
    done_reason: str | None = None
    eval_count: int | None = None
    prompt_eval_count: int | None = None
    wall_seconds: float | None = None
    gen_tok_s: float | None = None
    error: str | None = None
    requested_at: dt.datetime
    ingested_at: dt.datetime
    source_snapshot_id: str  # content hash of the response (or of the skip)

    @field_validator("submission_number", mode="before")
    @classmethod
    def _upper_strip(cls, v: t.Any) -> t.Any:
        return _non_blank(v).upper() if isinstance(v, str) else v

    @model_validator(mode="after")
    def _consistent(self) -> BronzeLlmResponseRecord:
        if self.status == "ok" and (self.content is None or self.model_digest is None):
            raise ValueError("an ok response needs its content and the model digest")
        if (self.status == "skipped_no_pages") != (not self.pages_sent):
            raise ValueError("pages_sent is empty exactly when the document was not sent")
        return self


class BronzeOpenFdaSafetyRecord(BaseModel):
    """One pull of recalls or adverse events (`bronze_openfda_safety`; ADR 0028).

    Append-only. A pull that found nothing is a row too, so "none found" always has a
    date and a list of the devices it was asked about. ``records`` holds each source
    record as JSON, minus the fields `ingest.openfda_safety` names as dropped.
    """

    source: SafetySource
    query: str  # the bulk file(s), or the event search
    # The devices this pull was asked about. Empty for enforcement, which only
    # supplies classes for the recall pull made with it.
    submissions_checked: list[str]
    total_available: int = Field(ge=0)  # in the bulk file, or matching the search
    records: list[str]
    source_last_updated: dt.date | None = None  # openFDA's own date; None on no match
    fetched_at: dt.datetime
    ingested_at: dt.datetime
    source_snapshot_id: str


# ---------------------------------------------------------------------------
# Silver
# ---------------------------------------------------------------------------


class DeviceRecord(BaseModel):
    """A single FDA-authorised AI-enabled device (development plan section 3)."""

    submission_number: str  # primary key, e.g. "K243456"
    device_name: str
    # Name exactly as the FDA lists it, or None when the FDA lists no company.
    # Never a substitute value: writing the device name here (as an earlier draft
    # did) is indistinguishable from a real applicant to every consumer.
    applicant_raw: str | None = None
    applicant_resolved: str | None = None  # populated by company_resolution.py
    decision_date: dt.date
    pathway: Pathway
    specialty_panel: str  # the FDA's own panel label
    specialty_category: str  # our curated taxonomy (config/specialty_taxonomy.yaml)
    product_code: str

    # PMA supplements keep their whole identifier in `submission_number`
    # (`P130020/S005`) because a supplement is its own authorisation; these carry
    # the split for openFDA lookups and device-family grouping (ADR 0012).
    pma_base_number: str | None = None
    pma_supplement_number: str | None = None

    # Optional until enrichment runs (ADR 0012). `None` means "not yet enriched",
    # which is a different claim from `False` — and for device_class, a different
    # claim from the FDA's own "unclassified".
    device_class: DeviceClass | None = None
    predicate_submission_number: str | None = None
    predicate_age_days: int | None = None
    has_pccp: bool | None = None
    pccp_summary: str | None = None
    cybersecurity_statement_present: bool | None = None

    source_url: str  # link back to the FDA record, for auditability

    # The bronze `source_snapshot_id` of the pull this row was read from, so every
    # silver version is self-identifying (ADR 0015 Decision 3). Row lineage, not
    # the build's snapshot: a device that has left the list keeps the id of the
    # last pull that carried it. The build-level snapshot is stamped on the Delta
    # commit instead (`bronze_to_silver.BuildStamp`).
    source_snapshot_id: str

    @field_validator("submission_number", "product_code", mode="before")
    @classmethod
    def _upper_strip(cls, v: t.Any) -> t.Any:
        return _non_blank(v).upper() if isinstance(v, str) else v

    @field_validator("device_name", "applicant_raw", "source_snapshot_id", mode="before")
    @classmethod
    def _strip(cls, v: t.Any) -> t.Any:
        return _non_blank(v) if isinstance(v, str) else v


class DeviceEnrichmentRecord(BaseModel):
    """openFDA-derived facts for one submission (`silver_device_enrichment`).

    Kept out of ``DeviceRecord`` deliberately (ADR 0013): rebuilding silver is a
    cheap, offline, deterministic operation, and it stays that way only if the
    remote fetch lives in its own table. ``build_silver`` left-joins this to fill
    ``DeviceRecord.device_class``; everything else is a research surface consumers
    join to, not part of the silver contract.

    Two tiers, independently populated, so `*_found` is per tier:

    ``classification_found``
        Tier 1 -- the ``classification`` endpoint, keyed by **product code**. 181
        codes cover all 1,614 devices, so this is where ``device_class`` is worth
        getting from.
    ``submission_found``
        Tier 2 -- ``510k`` / ``pma``, keyed by **submission number**. Per-device
        facts a product code cannot carry.
    """

    submission_number: str  # FK to DeviceRecord
    enriched_at: dt.datetime

    # -- tier 2: the submission endpoint ------------------------------------
    submission_found: bool
    endpoint: str | None = None  # "510k" or "pma"
    decision_code: str | None = None  # SESE, DENG, APPR, ...
    decision_description: str | None = None
    clearance_type: str | None = None
    date_received: dt.date | None = None
    # decision_date - date_received. The curated AI list cannot express this at
    # all, and FDA review duration is a trend the underwriting audience asks for.
    review_time_days: int | None = None
    # "Summary" (a public 510(k) summary PDF exists) vs "Statement" (none does).
    # This is the fetchability flag that scopes the future PDF pass (ADR 0013).
    statement_or_summary: str | None = None
    third_party_review: bool | None = None
    expedited_review: bool | None = None
    advisory_committee_description: str | None = None
    applicant_openfda: str | None = None  # the FDA's own spelling, for cross-check

    # -- tier 1: the classification endpoint --------------------------------
    classification_found: bool
    product_code: str | None = None
    device_class_raw: str | None = None  # "1"/"2"/"3" as openFDA returns it
    unclassified_reason: str | None = None
    regulation_number: str | None = None
    classification_specialty: str | None = None  # FDA's specialty, vs our panel
    classification_definition: str | None = None  # short free text, not narrative
    # FDA-assigned structured flag. A far better stage-1 input to the two-stage
    # mortality flag (ADR 0007) than keyword matching, and it costs nothing extra.
    life_sustain_support: bool | None = None
    implant: bool | None = None

    @field_validator("submission_number", mode="before")
    @classmethod
    def _upper_strip(cls, v: t.Any) -> t.Any:
        return _non_blank(v).upper() if isinstance(v, str) else v


class EvidenceRecord(BaseModel):
    """Evidence-quality fields extracted from device summary text.

    The mortality flag is the one judgement call in an otherwise structured
    pipeline, so it is stored as two auditable stages rather than one opaque
    boolean:

    ``mortality_keyword_flag``
        Stage 1 -- cheap deterministic keyword/regex pass. Always populated.
    ``mortality_confirmed_flag``
        Stage 2 -- ``None`` until a human or a logged LLM pass reviews it, then
        True/False. Only this field may gate the gold-layer mart.

    ``mortality_relevance_type`` says *how* a confirmed device is relevant
    (ADR 0024). It is set exactly when the confirmed flag is True.
    """

    submission_number: str  # FK to DeviceRecord

    # The performance fields are joined from `silver_device_performance` for the
    # curated devices (ADR 0023): the device's headline figures, extracted by the
    # LLM pass and checked. `None` means "no figure shipped", which is a different
    # claim from False ("the summary reports no sensitivity/specificity") -- the
    # same distinction ADR 0012 drew for the openFDA fields; that pass never writes
    # False. Demographics stay None: no LLM field but metrics has shipped.
    reports_sensitivity_specificity: bool | None = None
    sensitivity: float | None = Field(default=None, ge=0.0, le=1.0)
    specificity: float | None = Field(default=None, ge=0.0, le=1.0)
    discloses_demographics: bool | None = None
    demographic_summary: str | None = None
    # Which `silver_device_performance` run the three performance fields above were
    # joined from (ADR 0023); None = not joined. The figure's quote, page and basis
    # live on that table's row.
    performance_run_id: str | None = None

    # The evidence the mortality judgement was made from, verbatim.
    intended_use_text: str
    intended_use_source: str | None = None

    mortality_keyword_flag: bool
    mortality_confirmed_flag: bool | None = None
    mortality_review_method: ReviewMethod | None = None
    mortality_relevance_type: RelevanceType | None = None
    mortality_review_notes: str | None = None

    @field_validator("submission_number", mode="before")
    @classmethod
    def _upper_strip(cls, v: t.Any) -> t.Any:
        return _non_blank(v).upper() if isinstance(v, str) else v

    @model_validator(mode="after")
    def _confirmation_needs_provenance(self) -> EvidenceRecord:
        if self.mortality_confirmed_flag is not None and self.mortality_review_method is None:
            raise ValueError(
                "mortality_confirmed_flag requires mortality_review_method "
                "('human' or 'llm_assisted') so the confirmation stays auditable"
            )
        return self

    @model_validator(mode="after")
    def _relevance_type_goes_with_confirmation(self) -> EvidenceRecord:
        if self.mortality_confirmed_flag and self.mortality_relevance_type is None:
            raise ValueError(
                "a confirmed device requires mortality_relevance_type (ADR 0024): "
                f"one of {list(t.get_args(RelevanceType))}"
            )
        if not self.mortality_confirmed_flag and self.mortality_relevance_type is not None:
            raise ValueError(
                "mortality_relevance_type is only for a confirmed device (ADR 0024); "
                f"mortality_confirmed_flag is {self.mortality_confirmed_flag}"
            )
        return self


class OutcomeEvidenceRecord(BaseModel):
    """One curated study of one device (`silver_outcome_evidence`; ADR 0031).

    ``result`` is as the paper states it, with its interval, whichever way it went.
    A study of several devices has one row for each, so count distinct ``study_key``.
    """

    submission_number: str  # FK to DeviceRecord
    study_key: str  # the trial registration where there is one, else the PubMed ID
    product: str
    title: str
    pmid: str | None = None
    nct: str | None = None
    source_url: str
    year: int
    question: OutcomeQuestion
    version_match: OutcomeVersionMatch
    version_basis: str
    design: OutcomeDesign
    design_detail: str
    sample_size: int
    sample_unit: str
    outcome: str
    result: str
    limits: str
    interests: str  # funding, or an author's interest in the product
    checked_against: OutcomeCheckedAgainst
    review: OutcomeReview
    reviewer: str | None = None
    reviewed_on: dt.date | None = None

    @model_validator(mode="after")
    def _confirmation_names_its_reviewer(self) -> OutcomeEvidenceRecord:
        signed = (self.reviewer is not None, self.reviewed_on is not None)
        if self.review == "confirmed" and signed != (True, True):
            raise ValueError("a confirmed entry needs a reviewer and a reviewed_on date")
        if self.review == "unreviewed" and signed != (False, False):
            raise ValueError("an unreviewed entry has no reviewer or reviewed_on date")
        return self


class OutcomeSummary(BaseModel):
    """The mart's outcome columns for one device (ADR 0031): confirmed entries only.

    The strongest design says how a question was tested, never what the answer was.
    """

    submission_number: str
    outcome_evidence: str  # "recorded" or "none recorded"
    outcome_studies_predicts: int
    outcome_studies_use_changes: int
    outcome_use_strongest_design: str  # an OutcomeDesign, or "none recorded"
    outcome_reviews: int  # systematic reviews, in neither count above


class CriticalIllnessRecord(BaseModel):
    """One judgement on one device and condition (`silver_critical_illness_evidence`; ADR 0033).

    A device has a row for each condition and mechanism, so count distinct
    ``submission_number``. A device with no row has not been judged: never "not relevant".
    """

    submission_number: str  # FK to DeviceRecord
    condition: CiCondition
    relevant: bool
    ci_mechanism: CiMechanism | None = None  # None only when not relevant
    used_in: CiUsedIn | None = None
    definition_part: str | None = None
    evidence_quote: str
    source_url: str
    notes: str | None = None
    review: CiReview
    reviewer: str | None = None
    reviewed_on: dt.date | None = None

    @model_validator(mode="after")
    def _says_how_or_why_not(self) -> CriticalIllnessRecord:
        how = (self.ci_mechanism, self.used_in, self.definition_part)
        if self.relevant and None in how:
            raise ValueError("a relevant entry needs ci_mechanism, used_in and definition_part")
        if not self.relevant and how != (None, None, None):
            raise ValueError(
                "an entry that is not relevant has no ci_mechanism, used_in or definition_part"
            )
        if not self.relevant and self.notes is None:
            raise ValueError("an entry that is not relevant needs notes that say why")
        return self

    @model_validator(mode="after")
    def _confirmation_names_its_reviewer(self) -> CriticalIllnessRecord:
        signed = (self.reviewer is not None, self.reviewed_on is not None)
        if self.review == "confirmed" and signed != (True, True):
            raise ValueError("a confirmed entry needs a reviewer and a reviewed_on date")
        if self.review == "unreviewed" and signed != (False, False):
            raise ValueError("an unreviewed entry has no reviewer or reviewed_on date")
        return self


class CompanyRecord(BaseModel):
    """A resolved applicant/parent company."""

    resolved_name: str  # primary key
    raw_name_variants: list[str] = Field(default_factory=list)
    current_parent: str | None = None
    acquisition_history: list[str] = Field(default_factory=list)
    cumulative_device_count: int = Field(default=0, ge=0)
    primary_specialty_focus: str | None = None

    @field_validator("resolved_name", mode="before")
    @classmethod
    def _strip(cls, v: t.Any) -> t.Any:
        return _non_blank(v) if isinstance(v, str) else v


class DocumentExtractionRecord(BaseModel):
    """Deterministic facts read from one 510(k) Summary (`silver_document_extraction`).

    Issue 4 PR 4B (ADR 0019). One row per document, from its newest found fetch in
    ``bronze_summary_documents``. Every value carries the page it came from and how
    it was found; quotes are verbatim spans of the *normalised* page text. Evidence
    for silver and the leads, never a confirmed judgement (ADR 0007/0014).

    Predicates sit in parallel arrays (``predicate_numbers[i]`` was found on
    ``predicate_pages[i]`` by ``predicate_methods[i]`` under the heading
    ``predicate_sections[i]``), in document order.
    """

    submission_number: str  # FK to DeviceRecord
    extractor_version: str
    extracted_at: dt.datetime
    # Which bronze fetch this was read from.
    source_content_sha256: str
    source_snapshot_id: str | None = None
    source_fetched_at: dt.datetime
    text_class: TextClass | None = None
    page_count: int = Field(ge=0)

    # Segmentation: 1-based page numbers of each part of the PDF.
    letter_pages: list[int] = Field(default_factory=list)
    ifu_form_pages: list[int] = Field(default_factory=list)  # FDA 3881
    summary_pages: list[int] = Field(default_factory=list)

    predicate_numbers: list[str] = Field(default_factory=list)
    predicate_pages: list[int] = Field(default_factory=list)
    predicate_methods: list[str] = Field(default_factory=list)
    predicate_sections: list[str] = Field(default_factory=list)
    primary_predicate: str | None = None
    primary_predicate_page: int | None = None
    primary_predicate_method: PredicateMethod | None = None
    primary_predicate_basis: PrimaryPredicateBasis | None = None
    primary_predicate_quote: str | None = None
    reference_device_numbers: list[str] = Field(default_factory=list)

    # None = no readable Summary text, not "no statement" (ADR 0012).
    cybersecurity_statement_present: bool | None = None
    cybersecurity_basis: CybersecurityBasis
    cybersecurity_page: int | None = None
    cybersecurity_quote: str | None = None

    has_pccp: bool | None = None
    pccp_method: PccpMethod
    pccp_page: int | None = None
    pccp_quote: str | None = None
    pccp_reference_submission: str | None = None  # the earlier clearance, if inherited

    @field_validator("submission_number", mode="before")
    @classmethod
    def _upper_strip(cls, v: t.Any) -> t.Any:
        return _non_blank(v).upper() if isinstance(v, str) else v

    @model_validator(mode="after")
    def _consistent(self) -> DocumentExtractionRecord:
        n = len(self.predicate_numbers)
        if not (
            len(self.predicate_pages)
            == len(self.predicate_methods)
            == len(self.predicate_sections)
            == n
        ):
            raise ValueError("predicate arrays must be parallel")
        unknown = set(self.predicate_methods) - set(t.get_args(PredicateMethod))
        if unknown:
            raise ValueError(f"unknown predicate methods {sorted(unknown)}")
        if (
            self.primary_predicate is not None
            and self.primary_predicate not in self.predicate_numbers
        ):
            raise ValueError("primary_predicate must be one of predicate_numbers")
        if (self.has_pccp is None) != (self.pccp_method == "no_text"):
            raise ValueError("has_pccp is None exactly when pccp_method is 'no_text'")
        if (self.cybersecurity_statement_present is None) != (
            self.cybersecurity_basis == "no_text"
        ):
            raise ValueError(
                "cybersecurity_statement_present is None exactly when the basis is 'no_text'"
            )
        if (
            self.has_pccp is not None
            and self.pccp_method != "no_mention"
            and self.pccp_page is None
        ):
            raise ValueError("a has_pccp read from the text needs the page it came from")
        return self


class IntendedUseRecord(BaseModel):
    """A device's own intended-use statement, verbatim (`silver_intended_use`).

    Issue 4 PR 4C (ADR 0021). One row per extracted Summary. The page roles come
    from the `silver_document_extraction` row for the same PDF (``ifu_form_pages``,
    ``summary_pages``), not from a second segmentation, and the text is read from
    the bronze fetch with the same ``content_sha256``. ``intended_use_text`` is a
    span of the normalised page text (several form pages are joined by a blank
    line), so it is evidence a curator can check against the PDF, never a
    judgement (ADR 0007).
    """

    submission_number: str  # FK to DeviceRecord
    extractor_version: str
    extracted_at: dt.datetime
    # Which bronze fetch the text came from, and which 4B segmentation placed it.
    source_content_sha256: str
    source_url: str | None = None
    segmentation_version: str

    # None = no statement read (see the basis), not "no intended use" (ADR 0012).
    intended_use_text: str | None = None
    intended_use_basis: IntendedUseBasis
    intended_use_pages: list[int] = Field(default_factory=list)
    # The label the statement followed, verbatim ("Indications for Use (Describe)").
    intended_use_heading: str | None = None

    @field_validator("submission_number", mode="before")
    @classmethod
    def _upper_strip(cls, v: t.Any) -> t.Any:
        return _non_blank(v).upper() if isinstance(v, str) else v

    @model_validator(mode="after")
    def _consistent(self) -> IntendedUseRecord:
        unread = self.intended_use_basis in ("not_found", "no_text")
        if unread != (self.intended_use_text is None):
            raise ValueError("intended_use_text is None exactly when the basis is unread")
        if not unread and not self.intended_use_pages:
            raise ValueError("an intended use read from the text needs the page(s) it came from")
        return self


class LlmEvidenceRecord(BaseModel):
    """One study-evidence value proposed by a model and judged by code (`silver_llm_evidence`).

    Issue 4 PR 4D (ADR 0022). Rebuilt from ``bronze_llm_responses`` and the bronze
    page text by the deterministic checks; every value the model proposed is a row,
    rejected ones included (``accepted`` says which survive), so a rule change is
    measurable. The page is where the check found the quote, never the model's word.

    Evidence, never a judgement (ADR 0007): ``review_method`` is always
    ``llm_assisted``, and a risk ``clinical_endpoint`` is a curation lead
    (``curation_lead``), never ``mortality_confirmed_flag`` (ADR 0014).
    """

    submission_number: str  # FK to DeviceRecord
    # Provenance: which call (run, model digest, prompt) and which rules judged it.
    run_id: str
    model: str
    model_digest: str
    prompt_version: str
    checks_version: str
    review_method: ReviewMethod = "llm_assisted"
    requested_at: dt.datetime
    built_at: dt.datetime
    source_content_sha256: str

    field: EvidenceField
    # The value: enums and booleans as text, numbers as written (98.1 stays 98.1).
    value_text: str | None = None
    value_number: float | None = None
    value_bool: bool | None = None
    sample_unit: str | None = None
    # Metric only; applies_to / is_result None = not asked (the spike prompt).
    metric_index: int | None = None
    metric: str | None = None
    label: str | None = None
    context: str | None = None
    applies_to: str | None = None
    setting: str | None = None
    ci_low: float | None = None
    ci_high: float | None = None
    ci_sided: str | None = None
    is_result: bool | None = None

    quote: str | None = None
    quote_pages: list[int] = Field(default_factory=list)
    quote_status: CheckStatus | None = None  # the quote ladder alone
    check_status: CheckStatus  # after every rule
    accepted: bool
    needs_review: bool
    # An accepted risk endpoint (mortality / mace / hospitalisation / deterioration_risk):
    # "send to curation", never a flag (handoff §3 rule 8).
    curation_lead: bool = False

    @field_validator("submission_number", mode="before")
    @classmethod
    def _upper_strip(cls, v: t.Any) -> t.Any:
        return _non_blank(v).upper() if isinstance(v, str) else v

    @model_validator(mode="after")
    def _consistent(self) -> LlmEvidenceRecord:
        if self.review_method != "llm_assisted":
            raise ValueError("model-proposed evidence is always review_method='llm_assisted'")
        if self.accepted and self.check_status not in _ACCEPTED_STATUSES:
            raise ValueError(f"check_status {self.check_status!r} cannot be accepted")
        if not self.accepted and self.check_status in _ACCEPTED_STATUSES:
            raise ValueError(f"check_status {self.check_status!r} is an accepting status")
        if self.accepted and self.quote is not None and not self.quote_pages:
            raise ValueError("an accepted quote needs the page(s) the check found it on")
        if self.curation_lead and not (self.accepted and self.field == "clinical_endpoint"):
            raise ValueError("only an accepted clinical_endpoint can be a curation lead")
        return self


_ACCEPTED_STATUSES = frozenset(
    {"ok", "ok_loose", "absent", "ok_gapped", "ok_numbers", "ok_rescaled"}
)


class DevicePerformanceRecord(BaseModel):
    """One device's headline sensitivity and specificity (`silver_device_performance`).

    ADR 0023. Chosen deterministically from one LLM run's **accepted** metric rows
    in `silver_llm_evidence` that the model attributed to the subject device and
    marked as a result, standalone setting only. Values are proportions (0-1),
    converted from the figure as written, which is kept beside them. Every figure
    carries its quote, page(s) and the reason it was chosen, so a reviewer can check
    it against the PDF. Evidence, never a judgement (ADR 0007).

    A row exists for every document the run answered. ``reports_sensitivity_specificity``
    is True when either figure was chosen and None otherwise: the gold set measured
    the precision of accepted figures, not whether a missing one is truly absent, so
    the pass never claims "does not report" (ADR 0012's None vs False).
    """

    submission_number: str  # FK to DeviceRecord
    # Provenance: the run the figures came from, and the rules that judged them.
    run_id: str
    model: str
    model_digest: str
    prompt_version: str
    checks_version: str
    review_method: ReviewMethod = "llm_assisted"
    selection_version: str
    built_at: dt.datetime
    source_content_sha256: str

    reports_sensitivity_specificity: bool | None = None

    sensitivity: float | None = Field(default=None, ge=0.0, le=1.0)
    sensitivity_as_written: float | None = None
    sensitivity_label: str | None = None
    sensitivity_context: str | None = None
    sensitivity_quote: str | None = None
    sensitivity_pages: list[int] = Field(default_factory=list)
    sensitivity_basis: PerformanceBasis | None = None
    sensitivity_candidates: int = Field(default=0, ge=0)

    specificity: float | None = Field(default=None, ge=0.0, le=1.0)
    specificity_as_written: float | None = None
    specificity_label: str | None = None
    specificity_context: str | None = None
    specificity_quote: str | None = None
    specificity_pages: list[int] = Field(default_factory=list)
    specificity_basis: PerformanceBasis | None = None
    specificity_candidates: int = Field(default=0, ge=0)

    # True when a chosen figure was flagged by the checks, or picked from several.
    needs_review: bool = False

    @field_validator("submission_number", mode="before")
    @classmethod
    def _upper_strip(cls, v: t.Any) -> t.Any:
        return _non_blank(v).upper() if isinstance(v, str) else v

    @model_validator(mode="after")
    def _consistent(self) -> DevicePerformanceRecord:
        if self.review_method != "llm_assisted":
            raise ValueError("model-extracted performance is always review_method='llm_assisted'")
        for name in ("sensitivity", "specificity"):
            value = getattr(self, name)
            filled = (
                getattr(self, f"{name}_as_written") is not None,
                getattr(self, f"{name}_quote") is not None,
                bool(getattr(self, f"{name}_pages")),
                getattr(self, f"{name}_basis") is not None,
            )
            if value is None and any(filled):
                raise ValueError(f"{name}: provenance without a value")
            if value is not None and not all(filled):
                raise ValueError(f"{name}: a value needs its figure, quote, page(s) and basis")
            if value is not None and getattr(self, f"{name}_candidates") < 1:
                raise ValueError(f"{name}: a chosen value needs at least one candidate")
        chosen = self.sensitivity is not None or self.specificity is not None
        if self.reports_sensitivity_specificity is not (True if chosen else None):
            raise ValueError(
                "reports_sensitivity_specificity is True exactly when a figure was chosen, "
                "else None (never False: absence is not measured)"
            )
        return self


class PredicateDateRecord(BaseModel):
    """A predicate's FDA decision date, from openFDA (`silver_predicate_dates`).

    Most predicates are not AI devices and so are not in silver; their decision
    date comes from the existing openFDA client (ADR 0010), keyed by number. A
    materialised view of a remote service like the enrichment table: overwritten,
    and a miss is stored so a re-run does not refetch it.
    """

    submission_number: str  # the predicate's number
    fetched_at: dt.datetime
    found: bool
    endpoint: str | None = None
    decision_date: dt.date | None = None

    @field_validator("submission_number", mode="before")
    @classmethod
    def _upper_strip(cls, v: t.Any) -> t.Any:
        return _non_blank(v).upper() if isinstance(v, str) else v


class _SafetyLinkFields(BaseModel):
    """How a recall or event was tied to a device; on every row (ADR 0028)."""

    submission_number: str  # FK to DeviceRecord
    listed_numbers: list[str]  # the matching number(s) as the source wrote them
    link_method: SafetyLinkMethod
    link_status: SafetyLinkStatus
    link_agrees_on: list[str]  # of: maker, brand, product_code
    # True when the recall or event is dated before this submission's decision, so it
    # cannot be about the device as cleared here. None when the record has no date.
    predates_clearance: bool | None = None
    # Set when a person decided the link (config/safety_link_decisions.yaml, ADR 0030).
    link_decided_on: dt.date | None = None
    link_decision_reason: str | None = None
    link_decision_source: str | None = None  # where a reader can check the decision

    @model_validator(mode="after")
    def _the_rule_has_limits(self) -> _SafetyLinkFields:
        if self.link_decided_on is not None:
            return self
        if self.link_status == "rejected":
            raise ValueError("only a person can reject a link")
        if self.link_status == "accepted" and (
            not {"maker", "brand"} & set(self.link_agrees_on) or self.link_method == "pma_base"
        ):
            raise ValueError("an accepted link needs the device's own number and an agreement")
        return self


class DeviceRecallRecord(_SafetyLinkFields):
    """One recall item listing one device (`silver_device_recalls`; ADR 0028).

    A recall that lists several of our devices has one row for each, so count distinct
    ``recall_number``, never rows. ``recall_event_id`` groups the items of one action.
    """

    recall_number: str  # product_res_number, e.g. "Z-1482-2024"
    recall_event_id: str | None = None  # res_event_number
    # From enforcement; None = no enforcement record, not "unclassified".
    recall_class: RecallClass | None = None
    recall_status: str | None = None
    date_initiated: dt.date | None = None
    date_posted: dt.date | None = None
    date_terminated: dt.date | None = None
    recalling_firm: str | None = None
    product_code: str | None = None
    product_description: str | None = None
    reason: str | None = None
    root_cause: str | None = None
    source_last_updated: dt.date | None = None
    fetched_at: dt.datetime
    source_snapshot_id: str


class DeviceEventRecord(_SafetyLinkFields):
    """One adverse-event report naming one device (`silver_device_events`; ADR 0028).

    A report is an allegation: it does not establish that the device caused anything.
    """

    report_key: str  # mdr_report_key
    report_number: str | None = None
    event_type: str | None = None  # Death / Injury / Malfunction / Other, as reported
    date_received: dt.date | None = None
    date_of_event: dt.date | None = None
    brand_name: str | None = None
    manufacturer: str | None = None
    product_code: str | None = None
    product_problems: list[str] = Field(default_factory=list)
    source_last_updated: dt.date | None = None
    fetched_at: dt.datetime
    source_snapshot_id: str


class DeviceSafetyRecord(BaseModel):
    """Dated counts for one device (`silver_device_safety`; ADR 0028).

    Counts, never rates: nothing here knows how many devices are in use. A count is
    None when the device was not checked, and 0 only after a dated search that found
    nothing accepted. Neither reads as "safe".
    """

    submission_number: str  # FK to DeviceRecord
    built_at: dt.datetime

    recalls_status: SafetyStatus
    recalls_checked_at: dt.datetime | None = None
    recalls_source_last_updated: dt.date | None = None
    recalls: int | None = None  # distinct accepted recall numbers
    recall_events: int | None = None  # distinct actions behind them
    recalls_class_i: int | None = None
    recalls_class_ii: int | None = None
    recalls_class_iii: int | None = None
    recalls_class_unknown: int | None = None
    recalls_predating_clearance: int | None = None  # included in `recalls`
    recalls_needs_review: int | None = None  # not in `recalls`
    recalls_rejected: int | None = None  # not in `recalls`; a person decided
    first_recall_date: dt.date | None = None
    last_recall_date: dt.date | None = None

    events_status: SafetyStatus
    events_checked_at: dt.datetime | None = None
    events_source_last_updated: dt.date | None = None
    events: int | None = None  # accepted reports
    deaths: int | None = None
    injuries: int | None = None
    malfunctions: int | None = None
    other_events: int | None = None
    events_predating_clearance: int | None = None  # included in `events`
    events_needs_review: int | None = None  # not in `events`
    events_rejected: int | None = None  # not in `events`; a person decided
    first_event_date: dt.date | None = None
    last_event_date: dt.date | None = None

    @model_validator(mode="after")
    def _unchecked_has_no_count(self) -> DeviceSafetyRecord:
        for kind in ("recalls", "events"):
            unchecked = getattr(self, f"{kind}_status") == "not_checked"
            if unchecked != (getattr(self, kind) is None):
                raise ValueError(f"{kind} is None exactly when it was not checked")
            if unchecked != (getattr(self, f"{kind}_checked_at") is None):
                raise ValueError(f"{kind}: a checked device needs the date it was checked")
        return self


# ---------------------------------------------------------------------------
# Gold
# ---------------------------------------------------------------------------


class LeadRecord(BaseModel):
    """One movement between two silver snapshots worth a curator's look.

    Rows of the append-only `gold_device_leads` (ADR 0017). Built from signals
    available **before** curation (ADR 0016) -- never `mortality_confirmed_flag`,
    which a brand-new device cannot have yet. A lead is "look at this", not
    "this is mortality-relevant"; that judgement stays with the gold mart.
    """

    # When, and between which two content snapshots, the movement was seen.
    detected_at: dt.datetime
    prev_snapshot_id: str
    curr_snapshot_id: str
    prev_version: int
    curr_version: int

    submission_number: str
    movement: Movement
    changed_fields: list[str] = Field(default_factory=list)
    categories: list[str]

    # The device as it stands in the current snapshot (its last row, if removed).
    device_name: str
    applicant_resolved: str | None = None
    decision_date: dt.date  # the clearance date: the time-series axis
    pathway: Pathway
    specialty_category: str
    specialty_panel: str
    product_code: str
    device_class: DeviceClass | None = None

    # The pre-curation signals behind `categories`, kept as columns so a consumer
    # can filter without parsing the array.
    signal_new_submission: bool
    signal_cardiometabolic: bool
    signal_mortality_language: bool
    # Which text the stage-1 keyword pass hit, most device-specific first (ADR 0021):
    # summary_intended_use (the device's own statement, PR 4C), intended_use_text
    # (curated), classification_definition (product-code level) or device_name.
    mortality_language_source: str | None = None
    # openFDA's life-sustain/support flag; None = not enriched, not "no".
    signal_life_sustaining: bool | None = None
    # Silver's `has_pccp` (ADR 0019) on either side of the movement (ADR 0020);
    # None = no Summary read on either side, not "no PCCP". A signal, never a trigger.
    signal_pccp: bool | None = None

    source_url: str

    @field_validator("submission_number", mode="before")
    @classmethod
    def _upper_strip(cls, v: t.Any) -> t.Any:
        return _non_blank(v).upper() if isinstance(v, str) else v

    @field_validator("categories")
    @classmethod
    def _known_categories(cls, v: list[str]) -> list[str]:
        if not v:
            raise ValueError("a lead needs at least one category; otherwise it is not a lead")
        unknown = [c for c in v if c not in LEAD_CATEGORIES]
        if unknown:
            raise ValueError(
                f"unknown lead categories {unknown}; live categories are {list(LEAD_CATEGORIES)}"
            )
        return v


# Convenience: logical table name -> model, so callers do not hardcode schemas.
TABLE_MODELS: dict[str, type[BaseModel]] = {
    "bronze_fda_ai_list": BronzeFdaAiListRecord,
    "bronze_summary_documents": BronzeSummaryDocumentRecord,
    "bronze_llm_responses": BronzeLlmResponseRecord,
    "bronze_openfda_safety": BronzeOpenFdaSafetyRecord,
    "silver_devices": DeviceRecord,
    "silver_evidence": EvidenceRecord,
    "silver_outcome_evidence": OutcomeEvidenceRecord,
    "silver_critical_illness_evidence": CriticalIllnessRecord,
    "silver_document_extraction": DocumentExtractionRecord,
    "silver_predicate_dates": PredicateDateRecord,
    "silver_intended_use": IntendedUseRecord,
    "silver_llm_evidence": LlmEvidenceRecord,
    "silver_device_performance": DevicePerformanceRecord,
    "silver_device_recalls": DeviceRecallRecord,
    "silver_device_events": DeviceEventRecord,
    "silver_device_safety": DeviceSafetyRecord,
    "silver_companies": CompanyRecord,
    "gold_device_leads": LeadRecord,
}
