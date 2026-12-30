# 0026 — The December 2026 list update, and the weekly run order it exposed

**Verified 2026-12-29** by a full run of `scripts/local_weekly_run.sh` on the maintainer's
Mac (`logs/weekly-20261229-170353.log`, not committed). The live counts below were checked
against that log and the Delta tables. The "Enrich
before silver" figures came from a cloud rehearsal on a copy of the lakehouse; no log of it
is kept in the repo.

## The update

| | Previous pull | This pull |
|---|---|---|
| Snapshot | `b1efeb680371f44c` | `3fc7963e003a2fff` |
| Rows | 1,614 | **1,709** |
| Newest decision | 2026-06-29 | 2026-09-30 |

First real movement for `registry monitor`: 95 leads, all `added`, none changed or removed.
93 of 93 new Summaries were fetched (1,634 now in bronze). The other two new devices have
none to fetch: `K260980` filed a Statement, and `P250029` is a PMA.

The FDA page is now titled "List of Super Intelligence-Enabled Medical Devices" and its old
URL redirects. The CSV URL and headers did not change, so ingestion was unaffected.

## The run-order fault

The weekly script ran ingest, enrich, silver, mart, monitor, inspect. Two faults:

1. **`enrich-openfda` reads its device list from `silver_devices`.** Run before
   `build-silver`, it misses that week's new devices, so `fetch-summaries`, which reads the
   enrichment table, would miss them too.
2. **The document steps were missing.** `monitor` records each snapshot pair once
   (ADR 0017), so leads recorded without them never gain a PCCP or intended-use signal.

Both rehearsals started from the same lakehouse copy. The first added the document steps
but still enriched before silver; the second is the order now in the script.

| | Enrich before silver | Order now in the script |
|---|---|---|
| Devices enriched | 1,614 | 1,709 |
| Summaries fetched | 0 | 93 |
| `new_submission` | 95 | 95 |
| `cardiometabolic` | 10 | 10 |
| `mortality_language` | 2 | **5** |
| `pccp` | 0 | **21** |

The live run reproduced the second column exactly. Silver is now built twice on purpose:
once so enrichment sees new devices, once to join what was enriched.
`tests/test_local_weekly_run.py` guards the order, and that a failed step stops the run
before `monitor`.

## Leads for curation

`mortality_language`: `K260008` Deterioration Index Version 2 (Epic), `K261210`
Cleerly Plaque, `K253770` CardIQ Suite (GE), `K260023` TumorSight Risk, `K253561` Aperio
iQC DX Software. The first
three are also new `curation-candidates`. None is curated yet; the mart stays at 11 rows.
**Closed 2026-12-29 for those three:** curated in
[finding 0027](0027-relevance-types-and-first-leads-curated.md). `K260023` and `K253561` are
still unreviewed.

## Not failures, but worth knowing

- `monitor` warned that the previous snapshot held under 95% of the new one's rows
  (1,614 of 1,709). Here that is real growth, not a truncated pull.
- openFDA returned 404 for predicates `K124067` and `K130190`; the devices citing them
  (`K130831`, `K160338`) have no `predicate_age_days`.
- `-v` writes about 63,000 log lines per run, nearly all HTTP and Spark debug output.
- PMA documents are not fetched (ADR 0018), so `P250029` has no PCCP or intended-use signal.

## Still open

- `settings.fda_ai_list_url` still names the old page path and relies on the redirect.
  **Closed 2026-12-29:** it now names the new address, and a `live_network` test fails if
  the page moves again.

## How to re-check

- `uv run registry inspect` prints the pull history, document counts and the LEADS section.
- `uv run registry curation-candidates` lists the three candidates above.
- `scripts/local_weekly_run.sh` on an unchanged list should record no new leads: `monitor`
  reports the pair as already recorded.
