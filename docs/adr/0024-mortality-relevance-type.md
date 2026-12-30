# 0024 — A confirmed device says how it is mortality-relevant

**Status:** Accepted · **Date:** 2026-12-29
**Relates to:** [ADR 0007](0007-two-stage-mortality-flag.md), [ADR 0008](0008-generated-spark-schemas.md), [ADR 0014](0014-gold-mortality-mart.md) · [finding 0012](../../findings/0012-mortality-seed-curation.md), [finding 0022](../../findings/0022-device-intended-use.md), [finding 0027](../../findings/0027-relevance-types-and-first-leads-curated.md)

## Context

`mortality_confirmed_flag` is a yes or no. The confirmed devices are not alike: eCART
predicts death or ICU transfer, Loss of Pulse Detection says the heart has stopped now, and
HeartFlow measures plaque. In the mart they look the same, so a reader could take a
plaque measurement for a mortality prediction.

This matters more as curation widens. Finding 0012 admitted coronary plaque on the strength
of one named example (HeartFlow), and finding 0022 found 22 more coronary plaque and calcium
tools waiting. Most make no outcome claim. The maintainer decided on 2026-12-29 that they
belong in the mart, but marked as what they are.

## Decision 1 — three types, required on a confirmed device

`EvidenceRecord.mortality_relevance_type` (seed key `relevance_type`) is one of:

| Type | The intended use… | Example |
|---|---|---|
| `event_prediction` | gives a likelihood or risk of death, deterioration or an acute life-threatening event | eCART |
| `acute_event_detection` | says such an event is happening now | Loss of Pulse Detection |
| `risk_marker` | quantifies or characterises coronary plaque or calcium | HeartFlow Analysis |

It is required when `mortality_confirmed_flag` is true, and refused when the flag is false or
not yet set. The model and the seed loader both raise; neither guesses a default (ADR 0014
Decision 5).

## Decision 2 — the strongest stated claim wins

A device that does more than one thing takes the first type that applies, in the order
above. The AHI System detects hemodynamic instability and also gives the likelihood of a
future episode, so it is `event_prediction`. The claim must be in the intended use. A
calcium score that "may aid" prognosis is still a `risk_marker`, because the device outputs
a measurement and not a risk.

## Decision 3 — coronary plaque and calcium count without an outcome claim

Quantifying or characterising coronary plaque or calcium is enough for `risk_marker`. These
measurements are established predictors of cardiac events, so they matter for underwriting
even where the manufacturer claims only a measurement.

This is a closed exception. **Detecting or diagnosing a condition stays out**: arrhythmia, low
ejection fraction, coronary artery disease, amyloidosis, pulmonary hypertension, and coronary
physiology such as FFR-CT alone. So does plaque or calcium outside the coronary arteries.
Adding another marker needs a new ADR.

## Consequences

- The mart carries the type next to the evidence, so a consumer can filter to predictions.
- `mortality_confirmed_flag` alone still decides what enters the mart (ADR 0014 Decision 1).
  The type describes a row and never admits one.
- The mart will grow mostly with `risk_marker` rows as the backlog is curated. Row count alone
  then says less, and counts should be read by type.
- `EvidenceRecord` gains a column; its Spark schema follows automatically (ADR 0008).
- A curator must decide the type for every new confirmation.

## Alternatives considered

- **Leave plaque and calcium out.** Consistent with "no outcome claim, no entry", but drops
  devices the maintainer wants and contradicts the two HeartFlow entries.
- **Admit them untyped.** Simple, but it is the silent over-inclusion ADR 0007 warns about.
- **A separate mart for markers.** Two tables with the same columns, and every consumer
  who wants both must union them.
- **A list of types per device.** Faithful to multi-function devices, but harder to filter
  and count. The notes record the other functions.
