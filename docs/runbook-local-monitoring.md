# Runbook — weekly change monitoring on a local lakehouse

How to run the registry end to end on the Mac until durable storage exists
([ADR 0011](adr/0011-defer-durable-bronze-persistence.md)). The scheduled GitHub
workflow starts from an empty lakehouse every run, so **only a lakehouse that
persists between runs accumulates silver history, and only silver history produces
leads** ([ADR 0015](adr/0015-silver-snapshot-pairing.md),
ADR 0017 (`docs/adr/0017-leads-output-surface.md`, arriving with PR #14)). Today that is `./lakehouse` on this
machine. Back it up; it is not reconstructible.

Run from the repo root on `main`, on a JDK-17 host (CLAUDE.md). `registry monitor` and
the leads table arrive with Issue 3 PR B (#14); until then the script skips step 10. One
command does the whole sequence:

```bash
scripts/local_weekly_run.sh            # logs to logs/weekly-<timestamp>.log
```

`-v` writes about 63,000 log lines per run, nearly all of it HTTP and Spark debug output.
To see only each step, its results and the lead counts per category:

```bash
grep -E '^==>| (INFO|WARNING|ERROR) +registry|^(Fetched|Wrote|Appended|Enriched|Recorded|Warning|Not diffing|Stopped|Traceback)|^  (new_submission|cardiometabolic|mortality_language|life_sustaining|pccp) +[0-9]+$' logs/weekly-<timestamp>.log
```

If a step failed, also read the end of the log: the filter hides most of a traceback.

## The sequence, and what to look for at each step

| # | Command | Healthy output | Investigate when |
|---|---|---|---|
| 1 | `uv run registry ingest-fda-list -v` | `Appended ~1709 rows to bronze_fda_ai_list (snapshot <hash>)` | Rows well under ~1,500 (a truncated pull; see step 10), or a fetch error. The snapshot hash is the content hash: **the same hash as last week means the FDA list has not changed**, which is normal and frequent. |
| 2 | `uv run registry build-silver -v` | `Wrote N rows …` when the list changed, otherwise `… is already current …; nothing written` | It must run before step 3: `enrich-openfda` reads its device list from silver, so skipping this leaves new devices unenriched and their Summaries unfetched. |
| 3 | `uv run registry enrich-openfda -v` | `Enriched N devices`, with N equal to step 1's row count | N below step 1's count, or 429s. The cache persists only when `REGISTRY_OPENFDA_CACHE_DIR` is set; without it every run refetches. |
| 4 | `uv run registry fetch-summaries -v` | `Fetched N document(s)`, about one per new `K…` device that filed a Summary | It stops early on a 429 or 403. Wait, then re-run the script; it resumes. |
| 5 | `uv run registry extract-documents -v` | Row count grows by step 4's `found` | |
| 6 | `uv run registry extract-intended-use -v` | Same row count as step 5 | |
| 7 | `uv run registry enrich-predicates -v` | `Fetched N predicate decision date(s)` | 429s. |
| 8 | `uv run registry build-silver -v` | `Wrote N rows …` when steps 3 to 7 added anything, otherwise `… is already current …; nothing written` | It writes on a week where nothing changed: something upstream moved (a config edit, enrichment) — fine if you did that. |
| 9 | `uv run registry build-mart -v` | Row count of `gold_mortality_relevant` (11 today) | The count drops without a seed change. `WARNING the outcome study …` means an entry in `config/outcome_evidence.yaml` names a device that is not in the mart. An error naming that file means it has a slip; nothing was written ([ADR 0031](adr/0031-curated-outcome-evidence.md)). |
| 10 | `uv run registry monitor -v` | One of the four statuses below | Exit code 1 (history barrier). |
| 11 | `uv run registry fetch-safety -v` | `Fetched ~443 of ~60,000 recall(s) …` and `Fetched N event report(s) for <mart rows> confirmed device(s)` | It exits 1 on any partial read and stores nothing. The leads are already recorded; re-run this step and step 12. |
| 12 | `uv run registry build-safety -v` | `not checked 0` for recalls; the linked counts move by a few | A sudden drop, or a rise in `needs review only`: often a company recalling under a new name ([ADR 0029](adr/0029-a-product-code-alone-is-not-agreement.md)). `N older, back to <date>` counts devices no longer checked, usually because they left the mart. `WARNING the decision on …` means an entry in `config/safety_link_decisions.yaml` matches no link. List what is waiting with `uv run registry review-safety` ([ADR 0030](adr/0030-decisions-on-links-waiting-for-review.md)). |
| 13 | `uv run registry safety-alerts -v` | `Recorded N safety alert(s)`, then each one, the most serious first. `Nothing new` is the usual week. The first run records the reports already known as a baseline | `link not confirmed` means a person has to decide: run `review-safety`. It exits 1 if step 12 was skipped. Safe to re-run ([ADR 0032](adr/0032-safety-alerts.md)). |
| 14 | `uv run registry inspect` | Exit 0; GOLD section shows the confirmed devices, SAFETY the dated counts, SAFETY ALERTS the newest alerts | Exit non-zero: read the flagged section. |

**Do not run `monitor` before steps 3 to 8 have finished.** It records each snapshot pair
once (ADR 0017), so a lead recorded early never gains its PCCP or intended-use signal, and
a re-run appends nothing.

### Reading `registry monitor`

- **`Fewer than two distinct snapshots in silver; nothing to diff.`** Expected until
  the FDA list changes at least once after the snapshot stamp landed (PR #13). Not an
  error. The leads table is still created, empty.
- **`Recorded N lead(s) for <prev> -> <curr>`** followed by a count per category
  (`new_submission`, `cardiometabolic`, `mortality_language`, `life_sustaining`, `pccp`).
  This is the payoff. `new_submission` is every added device and is noisy by design;
  triage on the other categories (ADR 0016).
- **`Leads for <prev> -> <curr> are already in …; nothing appended.`** A re-run of a
  pair already recorded. Safe.
- **`Not diffing: unrecognised Delta operation …`** (exit 1). Something other than
  the pipeline touched silver (or Delta added an operation). See below.
- **`Warning: N removal lead(s) not recorded; the newest pull looks truncated.`**
  The newest pull carried < 95% of the previous one. Re-run step 1 before trusting
  removals; additions and changes were still recorded.
- The `deferred:` line (foundation-model) prints every run by design.

### Recovering from a history barrier

The walk over silver's history stops at a Delta operation it cannot classify, so the
monitor refuses to pair across it. To re-establish a baseline **without losing a
week's movement**:

1. Before the next ingest, run `uv run registry build-silver -v` against the
   **current** bronze. The barrier makes the gate rebuild, so this stamps a fresh
   version of the current snapshot above the barrier.
2. If the operation is known to leave rows alone, add it to
   `METADATA_ONLY_OPERATIONS` in `src/registry/tables.py` in a reviewed PR instead.

If you ingest first, the new snapshot becomes the only stamped version above the
barrier and that week's movement is never diffed.

### Looking at the leads directly

`inspect` has a LEADS section: totals, counts per category and the newest 15 leads. To
list more of them:

```bash
uv run python - <<'PY'
from registry.config.settings import get_settings
from registry.spark_session import get_spark
from registry.mart import leads
s = get_settings(); spark = get_spark(s)
leads.lead_counts(spark, s, grain="detection").show(50, truncate=False)
from registry import tables
(tables.read_table(spark, s, leads.LEADS_TABLE)
   .select("detected_at", "submission_number", "movement", "categories",
           "changed_fields", "device_name", "applicant_resolved", "specialty_category")
   .orderBy("detected_at", ascending=False).show(50, truncate=False))
PY
```

## Cadence

The FDA updates its AI-device list irregularly; weeks with an unchanged snapshot are
normal. The 2026-12-29 run took about 12 minutes, at least 8 of them openFDA
lookups. Those repeat every week, even when nothing moved, unless
`REGISTRY_OPENFDA_CACHE_DIR` is set. To schedule it, a
`launchd` agent or `cron` entry pointing at `scripts/local_weekly_run.sh` is enough;
the laptop must be awake and on a network that reaches `fda.gov`.
