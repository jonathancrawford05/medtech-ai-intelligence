# Architecture Decision Records

Each ADR captures one decision, the forces behind it, and what it costs. The
point is that a future session — human or agent — can read *why* something is
the way it is instead of re-litigating it or, worse, silently undoing it.

| # | Decision | Status |
|---|----------|--------|
| [0001](0001-local-spark-delta-substrate.md) | Local Spark + Delta Lake as the Databricks substrate | Accepted |
| [0002](0002-spark-delta-version-pinning.md) | Pin Spark 4.0 / Delta 4.0 / JDK 17 to match DBR 17.x LTS | Accepted |
| [0003](0003-docker-uv-over-conda.md) | Docker + uv for the local environment, not conda | Accepted |
| [0004](0004-config-driven-table-resolution.md) | Logical table names resolved through config | Accepted |
| [0005](0005-fda-ai-list-acquisition.md) | Prefer the FDA CSV export; scrape HTML only as fallback | Superseded by [0009](0009-fda-ai-list-acquisition-verified.md) |
| [0006](0006-config-package-layout.md) | Settings live at `registry.config`, not a top-level `config` package | Accepted |
| [0007](0007-two-stage-mortality-flag.md) | Mortality/MACE relevance is two auditable columns, not one | Accepted |
| [0008](0008-generated-spark-schemas.md) | Generate Spark schemas from the Pydantic models | Accepted |
| [0009](0009-fda-ai-list-acquisition-verified.md) | FDA list acquisition, live-verified: known CSV URL + link discovery | Accepted |
| [0010](0010-openfda-client.md) | openFDA client: endpoint routing, missing = None, on-disk cache | Accepted |
| [0011](0011-defer-durable-bronze-persistence.md) | Defer durable bronze persistence; Azure ADLS Gen2 is the target | Accepted |
| [0012](0012-silver-schema-and-supplement-handling.md) | Optional-until-enriched silver fields; PMA supplements stay whole keys | Accepted |
| [0013](0013-openfda-enrichment-architecture.md) | openFDA enrichment: a separate two-tier table; what the API cannot give | Accepted; Decision 4 superseded by [0019](0019-deterministic-summary-extraction.md) |
| [0014](0014-gold-mortality-mart.md) | The gold mortality mart filters on the confirmed flag alone | Accepted |
| [0015](0015-silver-snapshot-pairing.md) | Pair adjacent silver builds by content snapshot, via Delta time travel | Accepted (amended); "Reading history" superseded by [0017](0017-leads-output-surface.md) |
| [0016](0016-leads-filter-pre-curation-signals.md) | Leads are filtered on pre-curation signals, never the confirmed flag | Accepted; Decision 3's PCCP deferral superseded by [0020](0020-pccp-lead-category.md); Decision 2's `mortality_language` text precedence superseded by [0021](0021-device-intended-use.md) |
| [0017](0017-leads-output-surface.md) | Leads output: append-only gold table, `registry monitor`, fail-safe history walk | Accepted |
| [0018](0018-summary-document-acquisition.md) | 510(k) Summary acquisition: per-page text in append-only bronze; PDFs optional on disk; K-numbers only | Accepted |
| [0019](0019-deterministic-summary-extraction.md) | Deterministic Summary extraction: predicates (all + primary), cybersecurity presence, `has_pccp` from the FDA clearance letter | Accepted |
| [0020](0020-pccp-lead-category.md) | PCCP becomes a lead category: a signal from silver's `has_pccp`, never a trigger; PCCP share by year in `inspect` | Accepted |
| [0021](0021-device-intended-use.md) | Device-level intended use read verbatim from the Summary (reusing 4B's page roles); first in `mortality_language`'s precedence; a tag, never a movement; curation candidates | Accepted |
| [0022](0022-llm-assisted-evidence-extraction.md) | LLM-assisted study evidence: a local model proposes values with quotes, deterministic checks decide; raw answers in append-only bronze, checked evidence in silver; scoped, paced runs; a gold-set harness; evidence, never a flag | Accepted; Decision 4 amended by [0025](0025-a-difference-is-not-a-measure.md) and [0026](0026-a-quote-must-not-name-the-other-measure.md) |
| [0023](0023-shipping-llm-performance-figures.md) | Shipping LLM sensitivity / specificity: a per-device table (`silver_device_performance`), one figure per measure by a fixed rule, joined onto the curated rows; never False | Accepted |
| [0024](0024-mortality-relevance-type.md) | A confirmed device carries a relevance type: `event_prediction`, `acute_event_detection` or `risk_marker`; coronary plaque and calcium count as markers without an outcome claim | Accepted |
| [0025](0025-a-difference-is-not-a-measure.md) | A difference, change or superiority margin is rejected as a sensitivity or specificity, judged on the words around the figure | Accepted |
| [0026](0026-a-quote-must-not-name-the-other-measure.md) | A sensitivity whose quote names only specificity, or the reverse, is rejected whatever its label says | Accepted |
| [0027](0027-reading-the-plaque-and-calcium-exception.md) | How ADR 0024's plaque and calcium exception is read: extent counts, it must be coronary, the device itself must measure, and an unnamed risk is not a prediction | Accepted |
| [0028](0028-recalls-and-adverse-events.md) | Recalls (all devices) and adverse events (confirmed devices) from openFDA: a shared number needs the maker, brand or product code to agree, a shared PMA base always needs review; dated counts, never rates; whole uncached weekly pulls | Accepted; Decision 2 amended by [0029](0029-a-product-code-alone-is-not-agreement.md); Decisions 2 and 3 by [0030](0030-decisions-on-links-waiting-for-review.md) |
| [0029](0029-a-product-code-alone-is-not-agreement.md) | A product code alone does not confirm a safety link: the maker or brand must agree; company names are added to the alias file only with a primary source | Accepted |
| [0030](0030-decisions-on-links-waiting-for-review.md) | A person's decision on a recall or event link lives in a curated file, names its records and source, and always wins over the rule; rejected links are kept and counted apart | Accepted; Decisions 2 and 4 amended by [0031](0031-curated-outcome-evidence.md) |
| [0031](0031-curated-outcome-evidence.md) | Outcome studies are curated by hand, say whether they test prediction or use, and count in the mart only once a person confirms them; counts and the strongest design, never a score | Accepted |
| [0033](0033-critical-illness-judgements.md) | Critical illness judgements are curated by hand, one for each device, condition and mechanism, against two published definitions; an expected effect on claims is never recorded | Accepted |

## Writing a new one

Copy the shape of an existing record: Context, Decision, Consequences, and
Alternatives considered. Number sequentially. Never edit an accepted ADR to
reflect a new decision — add a new ADR and mark the old one `Superseded by
NNNN`. The history is the value.
