# 0032 — Safety alerts: each new recall or report is recorded once

**Status:** Accepted · **Date:** 2027-01-02
**Relates to:** [ADR 0014](0014-gold-mortality-mart.md), [ADR 0016](0016-leads-filter-pre-curation-signals.md) and [ADR 0017](0017-leads-output-surface.md) (the leads, which this does not change), [ADR 0028](0028-recalls-and-adverse-events.md) to [0030](0030-decisions-on-links-waiting-for-review.md) (the links it reads) · [finding 0038](../../findings/0038-safety-alerts.md)

## Context

The safety tables hold what is known today and are rebuilt every week. Nothing says what changed, so
a new recall on a confirmed device shows only as a count one higher than last week's.

## Decision 1 — a table of their own, not rows in the leads

`gold_safety_alerts` is append-only, like `gold_device_leads`, but separate. A lead is a movement
between two snapshots of the FDA list, and is built before curation. An alert is about a recall or a
report, on a device already in `gold_mortality_relevant`. It has no snapshot pair.

**Scope: the devices in the mart**, because adverse events are fetched only for those (ADR 0028).

## Decision 2 — bronze says what is new, not the time of the last run

| `change` | Recorded when |
|---|---|
| `baseline` | the record was already in the first pull that checked this device |
| `new` | it first appeared in a later pull |
| `link_accepted` | a link recorded as `needs_review` has since been accepted |
| `recall_class_changed` | FDA has published a class, or a different one |

- `baseline` rows are stored and counted, never listed as alerts. They stop the first run, and every
  newly confirmed device, from flooding the alerts with old reports.
- A late first run still finds what came between two pulls.
- A record that disappears and returns is not recorded again. Nor is a class that goes missing.
- A link accepted in the same run as its class changes gets both rows. A class is compared with the last
  **known** one, so a class that is missing for a while and returns unchanged is not a change.

## Decision 3 — links waiting for review are included, and say so

A serious recall must not wait, unseen, for someone to run `review-safety`. Rejected links are never
alerts. Rows are not withdrawn when a person later rejects a link: the table says what was known when.

## Decision 4 — refuse to run on old links

`safety-alerts` exits 1 when the newest pull has not been through `build-safety`. Otherwise a skipped
step would read as "nothing new".

## Consequences

- The weekly run has one more step, after `build-safety`. `inspect` shows the newest day's alerts.
- There is no email or message, as with the leads (ADR 0017, Decision 2).
- The most serious are printed first: deaths and Class I recalls, then injuries and Class II. Nothing is
  scored, and no count is a rate.
- A busy device gives frequent malfunction reports. They are recorded, not filtered.

## Alternatives considered

- **New categories in `gold_device_leads`.** Rejected: leads are keyed by snapshot pair and recorded
  once per pair, and must not depend on curation.
- **Compare the newest pull with the one before.** Rejected: a missed run would lose what arrived
  in between.
- **Only accepted links.** Rejected: see Decision 3.
- **Every device on the list.** Deferred: recalls already cover them all, but events do not.
