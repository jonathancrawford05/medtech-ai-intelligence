"""The gold mortality-relevant mart — the registry's actual deliverable.

Everything upstream of this is plumbing. This is the ranked list an underwriter
reads: FDA-authorised AI devices whose intended use concerns predicting,
stratifying or detecting risk of death or a major adverse cardiac event, or that
measure coronary plaque or calcium. `mortality_relevance_type` says which (ADR
0024), so a measurement never reads as a prediction.

**The mart filters on `mortality_confirmed_flag`, never on the keyword flag or
the specialty taxonomy.** ADR 0007 is explicit that this excludes devices nobody
has reviewed yet, and that this is the correct default: under-inclusion is
recoverable by reviewing more devices, silent over-inclusion is not recoverable
at all, because nobody downstream can tell a regex hit from a considered
judgement once it is in the table.

The specialty taxonomy is a *starting signal* for what to review, not a filter
here — a confirmed device outside cardiovascular/metabolic still qualifies, since
the panel names the reviewing committee rather than the clinical problem.

Every row carries the provenance of its judgement, so the mart can always answer
"why is this device here?" without a join back.
"""

from __future__ import annotations

import logging
from typing import Any

from pyspark.sql import DataFrame
from pyspark.sql import functions as F

from registry.config.settings import Settings, get_settings
from registry.schemas import NONE_RECORDED, EvidenceRecord, OutcomeSummary, spark_schema_for
from registry.transform import outcome_evidence
from registry.transform.mortality_seed import EVIDENCE_TABLE

logger = logging.getLogger(__name__)

MART_TABLE = "gold_mortality_relevant"
SILVER_TABLE = "silver_devices"

# What an underwriter needs on the row, and nothing else: what the device is, who
# owns it, when it was authorised, how risky the FDA thinks it is -- and why we
# say it is mortality-relevant.
_COLUMNS = [
    "submission_number",
    "device_name",
    "applicant_resolved",
    "applicant_raw",
    "decision_date",
    "pathway",
    "device_class",
    "specialty_category",
    "specialty_panel",
    "product_code",
    "intended_use_text",
    "intended_use_source",
    "mortality_relevance_type",
    "mortality_review_method",
    "mortality_review_notes",
    "mortality_keyword_flag",
    "keyword_disagrees",
    # The device's headline performance, from the LLM pass (ADR 0023): proportions,
    # None when no figure shipped (never "does not report"). The quote, page and how
    # the figure was chosen are on `silver_device_performance`, by performance_run_id.
    "reports_sensitivity_specificity",
    "sensitivity",
    "specificity",
    "performance_run_id",
    # Curated outcome studies (ADR 0031): counts of confirmed entries, never a score.
    # "none recorded" is not "no effect". The studies are on `silver_outcome_evidence`.
    "outcome_evidence",
    "outcome_studies_predicts",
    "outcome_studies_use_changes",
    "outcome_use_strongest_design",
    "outcome_reviews",
    "source_url",
]

_NO_OUTCOMES = {
    "outcome_evidence": NONE_RECORDED,
    "outcome_studies_predicts": 0,
    "outcome_studies_use_changes": 0,
    "outcome_use_strongest_design": NONE_RECORDED,
    "outcome_reviews": 0,
}


def qualifying_frame(spark, settings: Settings | None = None) -> DataFrame:
    """The mart as a DataFrame, newest authorisation first.

    Returned as a frame rather than collected rows so the schema survives an
    empty result: inferring types from a list of dicts fails the moment an
    optional column is null in every row, which is exactly the state the mart is
    in before anyone has curated anything.
    """
    from registry import tables

    settings = settings or get_settings()
    devices = tables.read_table(spark, settings, SILVER_TABLE)

    if not tables.table_exists(spark, settings, EVIDENCE_TABLE):
        logger.info(
            "No %s table; nothing has been curated, so the mart is empty. "
            "See docs/handoffs/cowork-spike-and-curation.md",
            EVIDENCE_TABLE,
        )
        evidence = spark.createDataFrame([], spark_schema_for(EvidenceRecord))
    else:
        evidence = tables.read_table(spark, settings, EVIDENCE_TABLE)

    outcomes = spark.createDataFrame(
        [
            s.model_dump()
            for s in outcome_evidence.summarise(outcome_evidence.read(spark, settings))
        ],
        spark_schema_for(OutcomeSummary),
    )

    return (
        devices.join(evidence, "submission_number", "inner")
        # `isNotNull() & isTrue()` rather than `== True`: None must not qualify,
        # and a null-safe comparison would let it through as unknown.
        .filter(F.col("mortality_confirmed_flag").isNotNull())
        .filter(F.col("mortality_confirmed_flag"))
        .withColumn(
            # Stage 1 said no, a curator said yes. Not an error -- either the
            # keyword list is too narrow or the judgement was generous -- but it
            # is the row worth a second look, so the mart surfaces it rather than
            # leaving it to be noticed.
            "keyword_disagrees",
            ~F.col("mortality_keyword_flag"),
        )
        .join(outcomes, "submission_number", "left")
        .fillna(_NO_OUTCOMES)
        .select(*_COLUMNS)
        .orderBy(F.col("decision_date").desc(), F.col("submission_number"))
    )


def build(spark, settings: Settings | None = None) -> list[dict[str, Any]]:
    """Collect the qualifying rows. Convenience over `qualifying_frame`."""
    return [row.asDict() for row in qualifying_frame(spark, settings).collect()]


def run(spark, settings: Settings | None = None) -> int:
    """Rebuild ``gold_mortality_relevant``. Derived state, so it overwrites.

    An empty mart is written rather than skipped: before anyone has curated, the
    honest answer is an empty table a consumer can query, not a missing one they
    have to special-case.
    """
    from registry import tables

    settings = settings or get_settings()
    df = qualifying_frame(spark, settings)
    tables.write_table(df, settings, MART_TABLE, mode="overwrite", merge_schema=True)
    # Counted from what was written: counting `df` would work out the joins again.
    written = tables.read_table(spark, settings, MART_TABLE).count()
    logger.info("Wrote %d row(s) to %s", written, MART_TABLE)
    return written


def written_devices(spark, settings: Settings | None = None) -> set[str]:
    """The devices in the mart as last written, without working it out again."""
    from registry import tables

    mart = tables.read_table(spark, settings, MART_TABLE)
    return {row["submission_number"] for row in mart.select("submission_number").collect()}
