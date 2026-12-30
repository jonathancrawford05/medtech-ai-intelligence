# 0027 — How the plaque and calcium exception is read

**Status:** Accepted · **Date:** 2026-12-30
**Relates to:** applies [ADR 0024](0024-mortality-relevance-type.md) Decisions 2 and 3, without changing them · [finding 0030](../../findings/0030-plaque-and-calcium-candidates-curated.md)

## Context

ADR 0024 admits a device that "quantifies or characterises coronary plaque or calcium" as a
`risk_marker`, and keeps out one that detects or diagnoses a condition. Judging 22 real
statements raised four questions its wording does not settle. They will come back with the
calcium devices still waiting (finding 0027).

## Decision — judge by the device's own statement

1. **"Presence and extent of coronary plaques" counts.** Extent is how much there is, so it
   is a measure. Presence alone would be detection and would not count.
2. **The statement must tie the plaque or calcium to the coronary arteries.** "Analysis of
   … plaque" or "the calcium score" with no mention of coronary plaque or calcium does not
   count (uOmnispace.CT).
3. **The device itself must give the measure.** Marking calcified plaque for another system
   to score does not count (TeraRecon Cardiovascular.Calcification.CT).
4. **"Risk" makes an `event_prediction` only when the statement says of what event.** AVIEW
   CAC's "risk stratification" is a calcium percentile for age and gender, and HealthCCS's
   "risk score" is about coronary artery disease, a condition. Both stay `risk_marker`.

One qualifying function is enough, even in a general suite (CardIQ Suite, cvi42).

## Consequences

- Seven of the 22 are confirmed on rule 1 alone. If "extent" is ever judged too weak, they
  leave together: `K190868`, `K202280`, `K242338`, `K212758`, `K242240`, `K251656`,
  `K260497`.
- Rules 2 and 3 can leave out a tool that does measure coronary calcium but does not say so.
  That is the recoverable error (ADR 0007).
- The rules read what the statement says, so two versions of a product can be judged
  differently if their statements differ.

## Alternatives considered

- **Require "quantification" in so many words.** Rejected: "presence and extent" is how most
  plaque tools say it, and Cleerly Labs would be out while Cleerly Plaque is in.
- **Take "calcium score" as coronary by convention.** Tempting, since it nearly always is.
  Rejected: it puts the curator's knowledge in place of the statement.
- **Count any risk category as `event_prediction`.** Rejected: a reader would take a
  percentile for the likelihood of an event, which ADR 0024 set out to prevent.
