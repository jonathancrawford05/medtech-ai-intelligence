# 0031 — Outcome studies are curated, counted by question, and confirmed by a person

**Status:** Accepted · **Date:** 2027-01-01
**Relates to:** [ADR 0007](0007-two-stage-mortality-flag.md) and [ADR 0014](0014-gold-mortality-mart.md) (the mart it adds to); amends [ADR 0030](0030-decisions-on-links-waiting-for-review.md) Decisions 2 and 4 · [finding 0037](../../findings/0037-outcome-evidence-seed.md)

## Context

The mart says which devices concern the risk of death. It does not say whether any study shows that
using one changes what happens to patients. Two different claims are easily mixed up: a score can
predict deaths well and still save nobody.

## Decision 1 — a curated file, one entry for each study and product

- Studies live in `config/outcome_evidence.yaml` and are written to `silver_outcome_evidence`, one row
  for each device.
- **`question` is required:** `predicts_outcome` or `use_changes_outcome`.
- **`version_match` is required:** `same`, `earlier` or `not_stated`, with `version_basis` saying how we
  know. Many studies tested a version older than the one FDA cleared.
- The result is recorded as the paper states it, with its interval. Null and unfavourable results are
  recorded like any other. `checked_against` says whether the full text or only the abstract was read.

## Decision 2 — nothing counts until the maintainer confirms it

- An agent may draft an entry, marked `review: unreviewed`. It reaches the silver table, and no count.
- A confirmed entry names its reviewer and date. An unreviewed one may have neither.

## Decision 3 — the mart carries counts, never a score

- Five columns: `outcome_evidence`, the number of studies for each question, the strongest design among
  the `use_changes_outcome` studies, and the number of systematic reviews.
- **A design is not an answer.** The strongest design for a device may be a randomised trial that found no
  benefit. The result is on the silver row.
- Order of strength: randomised trial, regression discontinuity, before-and-after, cohort.
- **Reviews are counted apart.** A review pools studies that may have entries here, so adding it would
  count them twice. Two papers on one registered trial count as one study.
- No entry reads `none recorded`, never "no effect".

## Decision 4 — curated files are read strictly, by shared code

- `curated_yaml.load_entries` reads this file and the safety decisions. A missing file, a missing,
  unknown or repeated key, or an invalid entry stops the build. A date in the future does too.
- `build-mart` reads the file before it writes anything.
- An entry whose device is not in the mart is listed as a warning. It does not stop the build, because a
  device can leave the mart.
- Decided safety links now carry `link_decision_source` beside the date and the reason.

## Consequences

- `build-mart` needs the file. With no studies it holds `studies: []`.
- The gold mart gains five columns at the next `build-mart`. Leads are not affected: they are built from
  silver, not from the mart.
- New studies are found by a person. Nothing searches PubMed or watches trials.

## Alternatives considered

- **An evidence score or a pooled effect.** Rejected: the studies differ in outcome, version and design,
  and one number would hide that.
- **Showing unreviewed entries in the mart with a label.** Rejected: a label is lost when the table is
  copied.
- **Stopping the build on an unknown device.** Rejected, as in ADR 0030: a warning is enough to see it.
