# CONTINUATION

Handoff state for the next session (human or agent). **Read this first, then
`docs/adr/README.md`.** Update this file at the end of every working session —
it is the only thing that survives a context window.

**Last updated:** 2027-01-02 · **Branch:** `feat/safety-alerts` (from `main` after PR #41 merged) — **safety alerts** ([ADR 0032](docs/adr/0032-safety-alerts.md), [finding 0038](findings/0038-safety-alerts.md)): `registry safety-alerts` records each new recall or adverse event on a mart device once, in the append-only `gold_safety_alerts`. It runs weekly after `build-safety`. On a copy: 74 baseline rows, 0 alerts. **Mac step after merge:** `registry safety-alerts`. Before it: PR #41 (merged; live mart rebuilt, 10 devices `recorded`), **13 of the 14 outcome entries confirmed** by the maintainer ([finding 0037](findings/0037-outcome-evidence-seed.md)); the Epic 11-hospital study (`42932707`) stays unreviewed until its full paper is read. Before it: PR #40 (merged; live tables rebuilt), **curated outcome studies** ([ADR 0031](docs/adr/0031-curated-outcome-evidence.md), [finding 0037](findings/0037-outcome-evidence-seed.md)): `config/outcome_evidence.yaml` holds studies on whether a device's score predicts outcomes or its use changes them. `build-mart` writes `silver_outcome_evidence` and adds counts to the mart. The 14 seed entries began as agent drafts marked `unreviewed`. Also fixes the two P3s of PR #37's review. Before it: PR #39 (merged; live safety tables rebuilt, 120 devices with a recall, 348 recalls, no link waiting), **the 120 waiting PMA links decided** ([finding 0036](findings/0036-deciding-the-pma-links.md)): the maintainer accepted 25 and rejected 95, so no link should be left waiting. 23 of the accepted ones are Cobalt and Crome recalls that began before `P980016/S939`, which is an AI inspection step in the factory; they stay marked `predates_clearance`. Every decision matched a link. Before it: PR #38 (merged; live safety tables rebuilt), **the first safety-link decisions** ([finding 0035](findings/0035-recording-link-decisions.md)): the maintainer accepted `K170250`'s recall and rejected the three Arthrex reports on `K183268`. On a copy: 117 devices with a recall (323 items), 74 reports, 120 links on 5 PMA devices still waiting. Before it: PR #37 (merged), **decisions on links waiting for review** ([ADR 0030](docs/adr/0030-decisions-on-links-waiting-for-review.md), [finding 0035](findings/0035-recording-link-decisions.md)): `config/safety_link_decisions.yaml` holds a person's accept or reject, which always wins over the link rule; `registry review-safety` lists what is waiting (124 links on 7 devices). An agent adds an entry only when the maintainer has decided it. Before it: PR #36 (merged; live tables rebuilt), **PR #35 review follow-up** ([ADR 0029](docs/adr/0029-a-product-code-alone-is-not-agreement.md), [finding 0034](findings/0034-product-code-alone-is-not-enough.md)): a recall or report that agrees on product code alone now needs review; the maker or brand must agree. UIH, BK Medical, BD and Koios/ClearView were checked against primary sources and added to the alias file. Totals stay at 116 devices, 322 recalls and 74 reports: `K170250` leaves, `P950009` joins. `inspect` says when some checks are older than the newest. FDA registers `K170250` under Focalyx, so its recall looks genuine. Before it: PR #35 (merged; live tables built, mart at 52 rows), **recalls and adverse events, Issue 5 stage A** ([ADR 0028](docs/adr/0028-recalls-and-adverse-events.md), [finding 0033](findings/0033-recalls-and-adverse-events.md)): `registry fetch-safety` pulls openFDA recalls for all 1,709 devices and event reports for the confirmed ones into append-only `bronze_openfda_safety`; `registry build-safety` links and counts them offline. On a copy: 116 devices with a recall (322 items), 74 reports on 4 confirmed devices, no confirmed device with a recall. Before it: PR #34 (merged), **more coronary calcium wordings; `K201710` and `K230112` curated** ([finding 0032](findings/0032-calcium-wordings-and-two-cac-leads.md)): both `risk_marker`, so the seed holds 180 judgements, 52 confirmed. No stored statement changes its stage-1 flag. The maintainer accepted `K201710` as a `risk_marker`. Still open: fix the intended-use reader for `K230112`. Before it: PR #33 (merged; live mart rebuilt, 50 rows), **stage 1 learns coronary calcium; the 19 calcium devices curated** ([finding 0031](findings/0031-stage-1-coronary-calcium.md)): 15 `risk_marker`, 4 negatives, so the seed holds 178 judgements, 50 confirmed. `registry inspect` counts the mart by type. Recorded leads are unchanged. Before it: PR #32, **the 22 plaque and calcium candidates curated** ([finding 0030](findings/0030-plaque-and-calcium-candidates-curated.md), read by [ADR 0027](docs/adr/0027-reading-the-plaque-and-calcium-exception.md)): 20 `risk_marker`, 2 negatives. The seed holds 159 judgements, 35 confirmed. Before it: PR #31 (merged), **PR #30 review follow-up** ([ADR 0026](docs/adr/0026-a-quote-must-not-name-the-other-measure.md), [finding 0029](findings/0029-other-measure-quoted-and-ghi.md)). The checks (`4d.4`) reject a sensitivity whose quote names only specificity, or the reverse: `K252284` loses its specificity, the one shipped figure that changes. `is_difference` catches two more wordings. `K231038` (GHI) is curated as `event_prediction`: 137 judgements, 15 confirmed. The live tables were rebuilt after merge (sensitivity 14, specificity 13, 15 mart rows). Before it: PR #30 (merged), **a difference is not a sensitivity** ([ADR 0025](docs/adr/0025-a-difference-is-not-a-measure.md), [finding 0028](findings/0028-difference-filed-as-sensitivity.md)). The checks (`4d.3`) now reject a difference, change or superiority margin filed as sensitivity or specificity. Over every stored LLM answer one shipped figure changes: `K250902` loses its 0.151. The live tables were rebuilt after merge (14 of 56 with a figure, 14 mart rows). Before it: PR #29 (merged), **relevance types** ([ADR 0024](docs/adr/0024-mortality-relevance-type.md), [finding 0027](findings/0027-relevance-types-and-first-leads-curated.md)). Every confirmed device now carries `mortality_relevance_type` (`event_prediction` / `acute_event_detection` / `risk_marker`); coronary plaque and calcium count as markers without an outcome claim. The 11 confirmed devices are typed and three of the first leads are added (`K260008`, `K261210`, `K253770`): 136 judgements, 14 confirmed. The maintainer accepted the three closest calls, and the live mart was rebuilt on 2026-12-30: 14 rows, all typed. Before it: PR #28 (merged), live tests out of the routine commands, the FDA page's new address, Node 24 actions. Before it: PR #27 (merged), **weekly run order** ([finding 0026](findings/0026-december-list-update-and-run-order.md)). `scripts/local_weekly_run.sh` now builds silver before `enrich-openfda` (which reads its device list from silver), runs the document steps, rebuilds silver, and only then runs `monitor`. The live run on 2026-12-29 picked up the FDA's December list (1,614 → **1,709** rows) and recorded the first real leads: **95**, all added devices. `tests/test_local_weekly_run.py` guards the order. Earlier: PR #26 (merged) shipped sensitivity / specificity ([ADR 0023](docs/adr/0023-shipping-llm-performance-figures.md)); the selection rule is now `perf.3` and its Mac run is recorded in [finding 0025](findings/0025-performance-figures-shipped.md).
**Suite:** see the PR B description for the current count (host JDK 21 locally; CI's JDK-17 image is authoritative), ruff clean; `live_network`
tests are deselected outside a network-permitted host — see §5.
**PRs #1, #2, #5, #6 merged to `main`.** Note #3 and #4 were stacked onto
branches rather than `main` and did not land until #6 brought them across —
target `main` unless a stack is deliberate.

---

## 1. Where the build actually is

| Phase | Status | Notes |
|-------|--------|-------|
| **0 — Scaffolding** | ✅ Done | uv + Docker, `get_spark()`, Delta round-trip, CI, ADRs |
| **1 — Ingestion** | ✅ Done | **Phase 1 acceptance met 2026-09-13** — a full-sized live pull landed in bronze both locally and on CI ([run 34764719600](https://github.com/jonathancrawford05/medtech-ai-intelligence/actions/runs/34764719600)): 1,614 rows fetched, parsed and written, 100% against the ≥95% criterion ([finding 0006](findings/0006-phase-1-acceptance-met.md), closing [0001](findings/0001-phase-1-live-ingestion-gap.md)). openFDA client built and verified against real fixtures (ADR 0010, [finding 0004](findings/0004-openfda-client.md)). Bronze is **not durably persisted** — deliberately deferred, see [ADR 0011](docs/adr/0011-defer-durable-bronze-persistence.md). |
| **2 — Silver transforms** | 🟡 Partial | `bronze_to_silver` builds `silver_devices` from the newest bronze pull — latest-`ingested_at` join, pathway from the submission prefix, date parsing, panel→specialty taxonomy, curated company resolution ([finding 0007](findings/0007-silver-build.md)). Enrichment-dependent fields are **`None` until their pass runs** ([ADR 0012](docs/adr/0012-silver-schema-and-supplement-handling.md)): `device_class` from openFDA (ADR 0013); predicate lineage, PCCP and cybersecurity from the Summary (PR 4B, ADR 0019). Never yet run over the 1,614-row live pull. **`registry inspect`** reads the lakehouse back and returns a verdict ([finding 0008](findings/0008-taxonomy-spelling-mismatch.md)). **Issue 4 (document pass):** PR 4A built the acquisition step: Summary PDFs → per-page text in append-only `bronze_summary_documents` ([ADR 0018](docs/adr/0018-summary-document-acquisition.md)). The full fetch ran 2026-10-10: **1,541/1,541 Summaries, 0 misses** ([finding 0019](findings/0019-full-scale-document-measures.md)). **PR 4B** reads it: `registry extract-documents` → `silver_document_extraction` (all predicates + primary, cybersecurity presence, `has_pccp` from the FDA clearance letter; [ADR 0019](docs/adr/0019-deterministic-summary-extraction.md)), joined by `build-silver` into `predicate_submission_number`, `predicate_age_days` (via `registry enrich-predicates`), `has_pccp`, `cybersecurity_statement_present`. Verified at full scale ([finding 0020](findings/0020-summary-extraction-built.md)): predicate 1,486/1,541 (96.4%), cybersecurity 471, PCCP 68 letter + 5 Summary positives, 2 corrections, 1 negation, 1 inherited (extractor `4b.2`). **PR 4C:** `registry extract-intended-use` → `silver_intended_use`, the device's own intended-use statement verbatim with page(s) and PDF URL, from 4B's stored page roles (not re-segmented); 19/21 on the recorded slice, full scale open ([ADR 0021](docs/adr/0021-device-intended-use.md), [finding 0022](findings/0022-device-intended-use.md)). **PR 4D:** LLM-assisted study evidence — `registry extract-evidence` (Ollama, Mac only) → append-only `bronze_llm_responses` → `registry build-evidence` → `silver_llm_evidence`, every value judged by deterministic checks, `review_method=llm_assisted` with digest/prompt/run id; `registry score-gold` scores a run against the gold set. Built and proved on the recorded slice only; no field populates `EvidenceRecord` until it clears a bar on a fresh gold draw ([ADR 0022](docs/adr/0022-llm-assisted-evidence-extraction.md), [finding 0024](findings/0024-llm-extraction-framework.md)). |
| **3 — Evidence & gold mart** | 🟡 Seeded | Mart mechanism built (ADR 0014). Mortality seed curated over the 154 cardiovascular devices: **11 confirmed mortality-relevant, 122 documented negatives, 21 omitted** ([finding 0012](findings/0012-mortality-seed-curation.md)). Since then three of the first leads, `K231038`, the 22 plaque and calcium candidates and 21 calcium devices were added, so the seed holds **180 judgements, 52 confirmed**, each confirmed one with a relevance type ([ADR 0024](docs/adr/0024-mortality-relevance-type.md), [finding 0027](findings/0027-relevance-types-and-first-leads-curated.md)). The live mart has 52 rows (0 `keyword_disagrees`), 41 of them `risk_marker` ([finding 0032](findings/0032-calcium-wordings-and-two-cac-leads.md)). |
| **4 — Monitoring** | 🟡 Running locally, first real movement recorded | PR A (#13, merged): silver self-identifying, rebuild gate, 90-day retention ([finding 0016](findings/0016-silver-snapshot-stamp-and-gate.md)). PR B (#14, merged): `registry monitor` diffs the two newest distinct snapshots and appends leads to `gold_device_leads` on pre-curation signals — new submission, cardiometabolic, mortality language, life-sustaining, and since PR 4B+ **PCCP** (from silver's `has_pccp`, a signal not a trigger; [ADR 0020](docs/adr/0020-pccp-lead-category.md)); since PR 4C `mortality_language` reads the device's own Summary statement first (`summary_intended_use`, read at build time, never a silver column, so never a movement; [ADR 0021](docs/adr/0021-device-intended-use.md)); foundation-model **deferred** ([ADR 0016](docs/adr/0016-leads-filter-pre-curation-signals.md), [ADR 0017](docs/adr/0017-leads-output-surface.md), [finding 0017](findings/0017-first-diff-run-and-lead-categories.md)). **First real movement recorded 2026-12-29:** two distinct snapshots (1,614 → 1,709 rows), 95 leads, all `added`: 10 cardiometabolic, 5 mortality language, 21 PCCP, 0 life-sustaining ([finding 0026](findings/0026-december-list-update-and-run-order.md)). `registry inspect` reports the table in a LEADS section, and the PCCP adoption trend (share by decision year, stock not movement) under EXTRACTION. |
| **Issue 5 — Safety signals** | 🟡 Stage A built | Recalls and adverse events from openFDA ([ADR 0028](docs/adr/0028-recalls-and-adverse-events.md); link rule amended by [ADR 0029](docs/adr/0029-a-product-code-alone-is-not-agreement.md) and [ADR 0030](docs/adr/0030-decisions-on-links-waiting-for-review.md)): `bronze_openfda_safety` → `silver_device_recalls`, `silver_device_events`, `silver_device_safety`. The live tables are built. New recalls and reports on mart devices are recorded in `gold_safety_alerts` ([ADR 0032](docs/adr/0032-safety-alerts.md)). Brand-name matching and ECRI are not started. |
| **5 — Databricks dry run** | 🟡 Mechanism built | `storage_mode=catalog` implemented and tested; not run against a real workspace |

Scope was deliberately kept narrow (one source, bronze only) per the brief:
get a working vertical slice before adding sources.

---

## 2. FDA acquisition — verified live, and the pipeline run end to end ✅

**Resolved.** The FDA path has now been checked against the real site (via a
browser on an unrestricted network; `fda.gov` is still blocked from the build
and dev-VM egress). Findings, and the code change they drove, are in
[ADR 0009](docs/adr/0009-fda-ai-list-acquisition-verified.md):

- The CSV/Excel/XML exports **do** exist. The CSV is at
  `https://www.fda.gov/media/178541/download?attachment` (a "Download a CSV File"
  link) — **not** the `?export=csv` / `/export?format=csv` URLs ADR 0005 guessed,
  which both 404. The old code silently fell back to HTML scraping on every run.
- Headers match `_HEADER_ALIASES` exactly; no alias changes were needed.
- The export is the full list — 1,615 data rows (~1,614 table entries), not a
  truncated page.

Code now tries the known CSV URL first, then **discovers** the CSV link off the
page if that url is gone, then falls back to HTML (see `fetch_raw` /
`_discover_csv_url`). `settings.fda_ai_list_csv_url` is env-overridable. Fixtures
were replaced with a real slice; `fda_ai_list_messy.csv` is kept for the defensive
cases. A `@pytest.mark.live_network` test hits the real endpoint (never in CI; run
it from a network that can reach `fda.gov`).

Next session with `fda.gov` access should run, to reconfirm:

```bash
uv run registry ingest-fda-list --dry-run --verbose   # expect ~1,600 rows, csv
uv run pytest -m live_network                          # end-to-end against the live site
```

That live run is now **automated**: `.github/workflows/scheduled-ingest.yml`
(weekly + manual) runs the real ingest on a network-permitted runner, then
`scripts/check_bronze_rowcount.py` asserts the pull is full-sized (≥
`INGEST_MIN_ROWS`, default 1500). Its first green run is what closes finding 0001;
until then that finding stays open. See `docs/scheduled-ingest.md` (incl. adding
the `OPENFDA_API_KEY` secret).

### 510(k) Summary acquisition (Issue 4, PR 4A) — built, not yet run live

`registry fetch-summaries [--limit N] [--only K…]` fetches the public Summary PDF
of every `K…` submission that `silver_device_enrichment` marks `Summary`. It tries
`cdrh_docs/pdf{int(yy)}/<K>.pdf` first and falls back to bare `pdf/`. Requests
are throttled to 1/s, and the pass stops on 429/403. It appends **per-page text**
(not PDFs) to `bronze_summary_documents`. The run resumes: submissions already in
bronze are skipped, and unchanged bytes are deduped by sha256. De Novo and PMA
documents are **deferred** and counted, because their URLs have not been verified.
PDF bytes go to an on-disk archive only when `REGISTRY_SUMMARY_PDF_ARCHIVE_DIR` is
set. `registry inspect` has a DOCUMENTS section that reports coverage and the
`text_class` split. All of this is in [ADR 0018](docs/adr/0018-summary-document-acquisition.md).

**Verified on the real slice, not yet at full scale.** The ten-document fixture
slice was recorded live on the Mac (2026-10-10) and is committed. It matched the
spike's measurements exactly ([finding 0018](findings/0018-summary-acquisition-built.md)).
`accessdata.fda.gov` is blocked from agent sessions, so the full fetch also runs on
the Mac, after merge:

```bash
uv run registry fetch-summaries -v            # ~1,541 docs at ~1/s ≈ 30 min
uv run registry inspect                       # DOCUMENTS section -> finding 0018's table
```

### 510(k) Summary extraction (Issue 4, PR 4B) — built, full scale open

Offline and deterministic ([ADR 0019](docs/adr/0019-deterministic-summary-extraction.md)):
normalise each page (ligatures, split/misread K-numbers), classify pages (FDA letter /
3881 form / Summary / unreadable), find label-style headings, then extract predicates
(`table` / `section` / `sentence`, a primary with its basis), the cybersecurity
presence flag, and `has_pccp` (correction letter → `False`; clearance-letter sentence →
`True`; else classified Summary mentions). Every value has page, method and quote.
On the Mac, before merge:

```bash
uv run pytest -m live_network -k pccp         # records finding 0019's PCCP cases + manifest
git add tests/fixtures && git commit -m "Record PCCP fixtures" && git push
uv run registry extract-documents -v          # full-scale yields -> finding 0020's table
uv run registry enrich-predicates -v          # predicate decision dates (api.fda.gov)
uv run registry build-silver && uv run registry inspect
```

### Device-level intended use (Issue 4, PR 4C) — built, full scale open

Offline ([ADR 0021](docs/adr/0021-device-intended-use.md)): `registry extract-intended-use`
joins `silver_document_extraction`'s page roles to the bronze fetch with the same sha and
reads the statement — 3881 form, else eSTAR form, else the Summary's Indications/Intended
Use section — into `silver_intended_use`. `LeadContext` reads it at build time as the
top `mortality_language` source. `registry curation-candidates` lists cardiometabolic
devices whose statement trips stage 1 and that the seed has not reviewed, and measures
`keyword_disagrees` on the 133 curated devices (excerpt vs statement). On the Mac:

```bash
uv run registry extract-intended-use -v      # coverage vs finding 0019's 1,537 / 1,541
uv run registry inspect                      # INTENDED USE: source shift to summary_intended_use
uv run registry curation-candidates --csv candidates.csv
```

Record the three outputs in [finding 0022](findings/0022-device-intended-use.md).

### LLM-assisted study evidence (Issue 4, PR 4D) — built, no live model run yet

[ADR 0022](docs/adr/0022-llm-assisted-evidence-extraction.md): the model sees only 4B's
located pages minus garbled ones, answers schema `4d.1` (JSON schema in Ollama's `format`,
temperature 0, seed 42, `think: false`, `num_predict` 3000), and is retried once then skipped.
`llm_extraction/checks.py` decides every value; nothing reaches `EvidenceRecord` or a
mortality flag (risk endpoints are `curation_lead`). Proved offline on the recorded slice
([finding 0024](findings/0024-llm-extraction-framework.md)). On the Mac, scoped and paced:

```bash
uv run pytest -m live_ollama                     # one real call: request shape + digest
caffeinate -i uv run registry extract-evidence --only K… -v     # e.g. the 11 confirmed first
# labelling: docs/handoffs/gold-v2-labelling.md (draw with --documents, blind agent prompt, review)
uv run registry draw-gold --prompt-version 4d.3 --out gold_set_v2.csv \
  --exclude-gold tests/fixtures/llm_extraction/gold_set_v1.csv   # label gold_set_v2.blind.csv
uv run registry merge-gold --key gold_set_v2.csv --labelled gold_set_v2.blind.csv --out gold_v2.csv
uv run registry score-gold --gold gold_v2.csv --prompt-version 4d.3 --bar <agreed>
uv run registry build-evidence                   # after any change to the checks; no model
uv run registry build-performance -v             # shipped sensitivity / specificity (ADR 0023)
```

Record the first run and the fresh gold score in finding 0024.

## 3. What exists, and where

```text
src/registry/
  config/settings.py     env-driven settings + table_ref() resolution
  spark_session.py       get_spark(); the ONLY local-vs-Databricks difference
  tables.py              read/write/exists by LOGICAL table name
  schemas.py             Pydantic models + generated Spark StructType mirrors
  cli.py                 `registry config | smoke | ingest-fda-list`
  ingest/fda_ai_list.py  CSV-export-first, HTML-fallback bronze ingester
  ingest/openfda_client.py  typed api.fda.gov client (510k/pma/classification), cache + backoff
  ingest/openfda_safety.py  recalls (bulk file, streamed) + adverse events -> bronze (ADR 0028)
  ingest/summary_documents.py  510(k) Summary PDFs -> per-page text in bronze (ADR 0018)
  transform/             bronze_to_silver, enrichment, taxonomy, company resolution, mortality seed,
                         document_extraction (Summary text -> predicates/cyber/PCCP), predicate_dates,
                         intended_use (device statement, from 4B's page roles),
                         safety_links (recalls and events -> devices, dated counts)
                         safety_decisions (a person's accept/reject on a link, from config/)
  mart/                  mortality_relevant (gold mart), leads (gold_device_leads),
                         safety_alerts (new recalls and reports on mart devices, ADR 0032),
                         curation_candidates (next seed batch + stage-1 agreement)
  monitor/differ.py      snapshot pairing + movement classification (Issue 3)
  llm_extraction/        4D: schema/prompt, page selection, Ollama provider, checks,
                         bronze_llm_responses -> silver_llm_evidence, gold-set harness
config/specialty_taxonomy.yaml   curated FDA panel -> our category
scripts/warm_delta_jars.py       stages Delta JARs (--stage-to / --from-dir)
scripts/check_bronze_rowcount.py Phase-1 acceptance gate (>= INGEST_MIN_ROWS)
.github/workflows/scheduled-ingest.yml  weekly/manual live ingest -> bronze + gate
tests/fixtures/openfda/          real (trimmed) openFDA captures + PROVENANCE.md
docs/adr/                        why things are the way they are
docs/pr-review-routine.md        review prompt: P0-P3 rubric + test-integrity gate
docs/validation-playbook.md      how each component gets validated
findings/                        what was actually verified, and what was not
```

### Conventions that matter

- **Never name a filesystem path in pipeline code.** Go through
  `settings.table_ref()` / `registry.tables`. This is what makes the Databricks
  migration a config change ([ADR 0004](docs/adr/0004-config-driven-table-resolution.md)).
- **Bronze is append-only.** Every pull is stamped with `ingested_at` and a
  content-hash `source_snapshot_id`. `write_table` warns if you overwrite a
  `bronze_` table.
- **TDD.** Tests were written before each module here and should continue to be.
  Fixtures live in `tests/fixtures/`; CI never hits the network.
- **Markers.** `make test-fast` skips JVM tests; `live_network` and `live_ollama`
  (a real local model, the Mac only) tests are never run in CI.

---

## 4. Next tasks, in the order they make sense

1. **Verify the FDA path live** — acquisition **done**; the bronze write is not.
   ADR 0009 verified the source by browser inspection, and a live dry run on
   2026-09-13 fetched and parsed all 1,614 rows ([finding 0005](findings/0005-first-live-ingest-attempt.md)).
   A full-size bronze **write** has still never run — that is the remaining half
   of [finding 0001](findings/0001-phase-1-live-ingestion-gap.md) and of the
   plan's Phase 1 acceptance. Easiest close: Actions → *Scheduled FDA ingest*.
2. ~~**`ingest/openfda_client.py`**~~ — **done** (ADR 0010, finding 0004). Typed
   `api.fda.gov` client over 510(k)/PMA/classification with submission-keyed
   caching (in-memory + optional `openfda_cache_dir`), 429/5xx backoff, and
   real-fixture tests. Note: no `de_novo` endpoint exists — De Novo grants come
   from `510k` (`decision_code=DENG`); PMA supplements split on `/`. Remaining:
   run its `live_network` tests on a net-permitted host.
3. **`transform/bronze_to_silver.py`** — join the AI list against openFDA by
   submission number to populate `DeviceRecord`. This is where the raw decision
   date gets parsed, `pathway` is derived from the submission-number prefix
   (`K…`→510k, `DEN…`→de_novo, `P…`→pma), and predicate lineage lands.
   Note bronze may hold several pulls: select the latest `ingested_at` per
   submission number before joining.
4. **`transform/company_resolution.py`** — start with a hand-maintained lookup in
   `config/`, ~20 applicants by volume. No M&A scraping (explicit non-goal).
5. ~~**Taxonomy loader**~~ — **done**. Reads `config/specialty_taxonomy.yaml`,
   normalises panel spellings, records uncurated panels in `unmapped_panels`.
6. ~~**Run the pipeline over the real 1,614-row pull**~~ — **done 2026-09-15**
   ([finding 0009](findings/0009-first-full-scale-silver-run.md)). 1,614 silver
   rows, one per submission, 0 missing raw values, dates parsing across 1995–2026.
   Found and fixed the FDA's own `Clinical Toxcicology` misspelling and a pull-history
   bug in `inspect`.
7. ~~**openFDA enrichment pass**~~ — **built and verified live 2026-09-15**
   ([ADR 0013](docs/adr/0013-openfda-enrichment-architecture.md),
   [finding 0010](findings/0010-live-openfda-enrichment.md)). Both tiers 100% over
   the real 1,614 rows; `device_class` fully populated; 99% Class II. Re-running is
   near-free via the disk cache. Note `api.fda.gov` is blocked from agent
   environments — live runs happen on the Mac.
8. **The PDF pass (roadmap Issue 4)** — **spike done, measured** ([finding 0011](findings/0011-pdf-spike.md)).
   60 Summary-only devices, stratified by decision year, fetched from
   `accessdata.fda.gov`: **100% fetch, 59/60 with a real text layer, 57/60 predicate
   K-numbers recovered by regex**. URL pattern confirmed (`cdrh_docs/pdf{int(yy)}/<K>.pdf`,
   bare `pdf/` for pre-2002). Verdict: **predicate lineage is regex-viable, not an OCR
   project** — build a fetch+regex pass (normalise the text layer first; it splits
   ligatures), route the small scanned tail (pre-2010) to a deferred OCR bucket.
   ~~PCCP is not in the summary text (0/60)~~ — **overturned at full scale by
   [finding 0019](findings/0019-full-scale-document-measures.md)**: the FDA clearance letter
   bundled in each PDF states a cleared PCCP verbatim in 68 documents (0% of 2022 clearances →
   11.0% of 2026's). Cybersecurity is mentioned in 30.6% at full scale (13% in the spike).
   **PR 4A (#17, merged):** the acquisition step. Summary PDFs become
   per-page text in `bronze_summary_documents`, fetched by `registry fetch-summaries`,
   with a `live_network` recorder for the handoff §2 fixture slice
   ([ADR 0018](docs/adr/0018-summary-document-acquisition.md),
   [finding 0018](findings/0018-summary-acquisition-built.md)). The real fixture
   slice was recorded on the Mac on 2026-10-10 and committed. pypdf reproduces
   the spike's pdf.js measurements, and glyph splitting still appears
   (`K092116`'s own number reads `K0921 16`), so 4B must normalise. The full fetch ran
   2026-10-10 (finding 0019). **PR 4B (this branch):** built — see §1 and [finding 0020](findings/0020-summary-extraction-built.md);
   the maintainer records the PCCP fixtures and runs `extract-documents` on the Mac before merge.
   **PR 4B (#19, merged).** **PR 4B+ (this branch):** `pccp` lead category +
   `signal_pccp` from silver's `has_pccp`, never a movement trigger (tested: populating or
   flipping `has_pccp` records no leads); `registry inspect` prints PCCP share by decision
   year, `clearance_letter` vs `summary_statement` ([ADR 0020](docs/adr/0020-pccp-lead-category.md),
   [finding 0021](findings/0021-pccp-lead-category.md)). **Maintainer step:** `registry inspect`
   on the Mac; the letter column should equal finding 0019's table — record it in finding 0021.
   **PR 4C (this branch):** device-level intended use, the top `mortality_language` source, and
   the curation-candidates report ([ADR 0021](docs/adr/0021-device-intended-use.md),
   [finding 0022](findings/0022-device-intended-use.md)). **Maintainer step:** the three
   full-scale measures in finding 0022 (`extract-intended-use`, `inspect`,
   `curation-candidates`) on the Mac. **Next: PR 4D** (LLM-assisted study facts; gold set
   first). Handoff: `docs/handoffs/issue-4-document-pass.md`. **4D spike (153 / 153
   cardiovascular/metabolic Summaries, local `qwen3:14b`, 5.9 h model time):** with the
   deterministic quote checks, 8% of metrics and 6% of scalar values are rejected, and every
   fabrication seen is among them; 10% of accepted metrics carry the wrong measure name. The
   endpoint field finds 9 / 11 confirmed devices as risk outputs plus 6 curation leads. Gold
   set pending ([finding 0023](findings/0023-local-llm-extraction-spike.md)).
   **PR 4D (this branch):** the framework — schema `4d.1`, the checks (ported, 57 / 58 gold
   statuses reproduced), the garble test, the Ollama provider, the two tables, the gold
   harness ([ADR 0022](docs/adr/0022-llm-assisted-evidence-extraction.md),
   [finding 0024](findings/0024-llm-extraction-framework.md)). **Maintainer steps (Mac):**
   `pytest -m live_ollama`; a scoped `extract-evidence` run (the 11 confirmed first); a fresh
   gold draw from that run, scored with `score-gold`; the repeatability re-run carried from
   finding 0023. Only a field that clears the bar then feeds `EvidenceRecord` (a later PR).
   **Gold v2 (the test set, 2026-10-22):** metrics clear 90% (14 / 15 accepted right,
   weighted ~91%, every rejection wrong); scalars and the endpoint do not have the rows.
   **Decided: ship metrics next.** **PR #25 merged.** **This branch:** `build-performance`
   → `silver_device_performance` (one figure per measure, `perf.1`), joined onto the
   curated rows of `silver_evidence` by `build-mart`
   ([ADR 0023](docs/adr/0023-shipping-llm-performance-figures.md),
   [finding 0025](findings/0025-performance-figures-shipped.md)). **Mac step:**
   `build-performance -v` then `build-mart`; record the counts. Every other LLM field
   stays unshipped. The gold mart now carries the figures too (sensitivity, specificity,
   `reports_sensitivity_specificity`, `performance_run_id`).
   Curation from the spike: SignalHF `K230842`, Tempus ECG-AF `K233549`, GHI `K231038` (done),
   (unsure) VISENSIA `K081140` to the next seed batch.
   Open from 4A: De Novo/PMA document URLs unverified (deferred, counted);
   `pypdf` vs pdf.js glyph splitting to be read from the fixture manifest.
   **Roadmap follow-up (PR #11 review nit) — done in PR 4B as [ADR 0019](docs/adr/0019-deterministic-summary-extraction.md):** PR 4B adds a new ADR amending **ADR 0013 Decision 4** to record that PCCP
   **is** signalled by the FDA clearance letter and `has_pccp` is populated from it (correction
   letters and explicit negations read as `False`); `pccp_summary` stays `None`. Supersede, do
   not edit the accepted ADR. **Do not** write the "PCCP absent" ADR this item once called for.
9. ~~**Curation backlog surfaced by the full run**~~ — **aliases swept**
   ([finding 0013](findings/0013-company-alias-sweep.md)). `config/company_aliases.yaml`
   extended: GE consolidated to **109 authorisations (now the #1 applicant, ahead of
   Siemens)** — the split was 8x worse than the "76 across three" finding 0009 saw;
   missed spellings of Philips/Siemens/Canon/United Imaging/Fujifilm/Medtronic/BSC/Nanox
   merged; single-company AI tail consolidated. Matched rows 390→760; unmatched 1,224→854.
   No matching-logic change. Varian→Siemens and Arterys (M&A) left separate and noted.
   **Still open:** the alias table has no coverage test — add a volume-based threshold, not
   a zero-miss assertion (same reasoning as the taxonomy).
10. ~~**The two-stage mortality flag**~~ — **mechanism built AND seeded** ([ADR 0014](docs/adr/0014-gold-mortality-mart.md),
    [finding 0012](findings/0012-mortality-seed-curation.md)). `config/mortality_seed.yaml`
    now holds 133 curated judgements (11 true, 122 false) over the cardiovascular set, all
    `review_method: llm_assisted` with verbatim intended-use evidence + source URLs. The mart
    is no longer empty: `build-mart` writes **11 rows**. Run it on a JDK-17/Py-3.11 host (the
    dev VM is 3.10 / no JDK 17 — §5). Some entries can be upgraded to `human` after Jonathan
    reviews them; K231038 (Edwards hypoperfusion), first omitted for want of a clean IFU,
    is curated since 2026-12-30 (finding 0029). **`registry inspect` now has a GOLD section** (2026-09-26): it reports
    the mart rows, the `keyword_disagrees` count, the specialty split and the leads newest-first
    — the missing surface that made gold look empty even when the mart held 11 rows. Absent mart
    prints a "run build-mart" note; empty mart is not a failure (ADR 0014).
    **2026-12-29:** 136 judgements, 14 confirmed, each with a relevance type (ADR 0024).
    **Open** ([finding 0027](findings/0027-relevance-types-and-first-leads-curated.md)): ~~22 plaque
    and calcium candidates to curate~~ (done, finding 0030); **done, finding 0031:** about 19 calcium-scoring devices the candidates report
    misses because stage 1 has no calcium term. ~~`K250902`'s shipped sensitivity (0.151) is a
    difference from its predicate~~ — now rejected ([ADR 0025](docs/adr/0025-a-difference-is-not-a-measure.md)).
11. ~~**Widen the stage-1 keyword list, but from evidence**~~ — **done 2026-09-26**
    ([finding 0014](findings/0014-stage1-keyword-widening.md)). Widened from the curated seed,
    not from the one "cardiac risk stratification" example: 7 terms added, each tracing to a
    distinct `confirmed=true` device in finding 0012 (hemodynamic instability, hypotension, loss
    of pulse, hemorrhage, deterioration, plaque, hypoperfusion). `keyword_disagrees` over the
    committed seed drops **8 → 0** with **zero** new hits on the 122 curated negatives. Stage 1
    stays a lead flag, never the mart filter (ADR 0014). Covered by
    `test_mortality_seed.py::TestStage1KeywordCoverage`.
12. **Issue 3 — change monitoring** ([handoff](docs/handoffs/issue-3-change-monitoring.md)).
    ~~**PR A**~~ — **merged (#13).** ADR 0015 plumbing: row + commit stamps, the snapshot+content
    rebuild gate, 90-day retention, `tables` history helpers; relative-root `ALTER` fix.
    **PR B (#14, merged).** `monitor/differ.py` pairs the newest silver version of
    each of the two most recent distinct commit-stamp snapshots (time travel) and classifies one
    movement per submission: `added` / `changed` / `removed` (`on_list` from the row-vs-commit
    stamp; the row stamp itself is never compared). `mart/leads.py` turns movements into leads on
    **pre-curation signals only** (ADR 0016 — never `mortality_confirmed_flag`), records them
    append-only once per snapshot pair (ADR 0017), suppresses removals from a pull < 95% of the
    previous one, and `lead_counts` gives the time series. `tables.walk_history` now **fails safe**:
    an operation in neither `DATA_WRITE_OPERATIONS` nor `METADATA_ONLY_OPERATIONS` stops the walk as
    an unstamped write (gate rebuilds; differ refuses to pair across it and `monitor` exits 1).
    **Run order on a real lakehouse:** `ingest-fda-list` → `build-silver` → `enrich-openfda` →
    `fetch-summaries` → `extract-documents` → `extract-intended-use` → `enrich-predicates` →
    `build-silver` → `build-mart` → `monitor`, as `scripts/local_weekly_run.sh` does
    ([finding 0026](findings/0026-december-list-update-and-run-order.md)). First real leads
    recorded 2026-12-29.
    **Open follow-ups:** (a) ~~`mortality_language` is weak~~ — since PR 4C it reads the
    device's own Summary statement first (ADR 0021); devices with no Summary keep the old sources; (b) foundation-model needs a curated keyword set
    and an ADR before it can be a category; PCCP is a category since PR 4B+ (ADR 0020); (c) withdrawn devices are still
    current rows in silver and so in the gold mart — the `removed` lead now labels them, but the
    mart does not filter them (decide separately); (d) wire `registry monitor` into the
    scheduled-ingest workflow when a consumer wants a notification (ADR 0017 Decision 2);
    (e) ~~a `registry inspect` LEADS section~~ **done 2026-10-10**: total rows, per-category
    counts (zeros shown), newest leads with movement + `changed_fields`; absent → "run registry
    monitor", empty → reported, not a failure. The GOLD section now says "confirmed devices" so
    "leads" means `gold_device_leads` only; (f) a run-log table so pairs with zero leads
    (and A→B→A→B) are recognised as done (ADR 0017 limitations).
13. Phase 5 per the development plan (Databricks dry run).

---

## 5. Known gaps and traps

- **Curated config is not validated by curated fixtures.** `specialty_taxonomy.yaml`
  spelled a panel `General & Plastic Surgery` where the FDA export says
  `General and Plastic Surgery`; every taxonomy test passed because every test
  used *our* spelling. Two real rows silently became `other`. Lookups are now
  normalised and a test reads panel labels straight out of the real-export
  fixture ([finding 0008](findings/0008-taxonomy-spelling-mismatch.md)). The same
  hole is still open for `company_aliases.yaml`.
- **The JDK-17 image cannot be built from the Claude Code cloud container.** Its egress
  policy denies `deb.debian.org` (HTTP 403 at `apt-get install openjdk-17-jdk-headless`),
  and `dockerd` is not started by default there (`dockerd &` first). The host has JDK 21,
  which Spark 4.0 supports, so `uv run pytest -m "not live_network"` runs the Spark tests
  there; treat CI's image run as the JDK-17 result. Do not change the JDK 17 pin (ADR 0002).
- **`registry monitor` exits 1 on a history barrier** (an unclassified Delta operation in
  silver's history, ADR 0017 Decision 3). Recovery: run `registry build-silver` against
  the current bronze **before the next ingest**, to put a new baseline above the stop.
  Otherwise that cycle's FDA change is never diffed. Expect Databricks maintenance
  operations (e.g. `REORG`) to appear as unknowns in Phase 5.
- **Relative lakehouse roots.** The default `lakehouse_root` is `./lakehouse`, but Delta's
  SQL path identifier (`delta.` + back-quoted path) resolves only absolute paths. Any
  `spark.sql` against a path table must use `DeltaTable.detail().location`, as
  `tables.set_table_properties` does ([finding 0016](findings/0016-silver-snapshot-stamp-and-gate.md)).
  In tests, Spark resolves relative paths against the JVM's `user.dir`, not Python's cwd:
  `monkeypatch.chdir` does not isolate a relative root.
- **`make test`, `make test-fast` and the compose `test` service deselect the live tests;
  `make test-live` runs them** (`tests/test_live_test_selection.py`). Some
  `live_network` tests are recorders that re-download FDA documents and rewrite
  `tests/fixtures/`, so review the diff after `make test-live`. A bare `pytest`
  still selects live tests.

- **Docker image built + Phase 0 verified (2026-09-06).** Built on Apple Silicon
  and `registry smoke` inside the image printed `Spark 4.0.1 up.` +
  `Delta round-trip OK (1 row).` This also confirms the Delta-JAR staging-order fix
  held — the in-build classpath assertion passed, so the image is not silently
  missing its JARs. If `pip install uv==0.8.17` ever breaks, the canonical
  alternative is `COPY --from=ghcr.io/astral-sh/uv:0.8.17 /uv /bin/`.
- **JDK arch handling (fixed 2026-09-06).** `JAVA_HOME` used to be hard-coded to
  `…-openjdk-amd64`, which broke native arm64 builds (`docker compose` on Apple
  Silicon) with `JAVA_GATEWAY_EXITED`. The Dockerfile now derives `JAVA_HOME` from
  the installed JDK (symlinked to `/opt/java`), so plain `make docker-build` /
  `docker compose run --rm test` work on both arm64 and amd64. Add
  `--platform linux/amd64` only if you deliberately want amd64 parity with CI/DBR.
- **Spark 4.0 needs JDK 17+.** The dev VM behind the desktop app has only JDK 11,
  so the 10 Spark tests and `registry smoke` are not run there — the image (JDK 17)
  or CI is the place for them.
- **Local-mode driver binding.** Spark binds to `127.0.0.1` for both
  `spark.driver.host` and `spark.driver.bindAddress` when the master is `local*`.
  This is not cosmetic: in this container the hostname resolved to `192.0.2.2`
  (a TEST-NET address), the driver advertised an address it was not listening on,
  and every Spark test failed with "Connection refused". Do not remove that
  pairing — and if you set one, set both.
- **Delta JARs are not in the `delta-spark` wheel.** They are Ivy-resolved from
  Maven on first session start, which is slow and fails on a restricted network.
  `scripts/warm_delta_jars.py` stages them into `pyspark/jars`;
  `_delta_jars_on_classpath()` then skips Maven entirely. Run
  `make install` (not bare `uv sync`) to get this.
- **`get_settings()` is `lru_cache`d.** Tests that manipulate `REGISTRY_*` env
  vars should construct `Settings()` directly, or call
  `get_settings.cache_clear()`. A `conftest.py` autouse fixture strips stray
  `REGISTRY_*` vars so a developer's shell cannot change test outcomes.
- **Spark tests are slow** (~30s of the ~40s suite) because of JVM startup. The
  SparkSession fixture is session-scoped; keep it that way.

---

## 6. Working agreement for agent sessions

- Work on the branch named at the top of this file unless told otherwise.
- Write the test first. Every module here was built that way.
- Run `make lint && make test` before committing; both must be clean.
- Record any decision a future session might otherwise re-litigate as a new ADR
  in `docs/adr/` — do not edit an accepted one, supersede it.
- Update sections 1, 2 and 4 of this file before ending a session. Leaving it
  stale is worse than leaving it empty.
- Keep scope narrow: one source working end to end beats four half-wired.
