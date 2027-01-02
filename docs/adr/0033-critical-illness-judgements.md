# 0033 — Critical illness judgements are curated by device, condition and mechanism

**Status:** Accepted · **Date:** 2027-01-02
**Relates to:** [ADR 0007](0007-two-stage-mortality-flag.md) and [ADR 0014](0014-gold-mortality-mart.md) (the two stages it copies), [ADR 0031](0031-curated-outcome-evidence.md) (the review rule and the strict loader)

## Context

A critical illness policy pays on a diagnosis that meets its wording, not on a risk of death. So the
devices that matter to it are not the ones in the mortality mart. The maintainer approved a second list on
2027-01-02. The plan is `docs/handoffs/issue-6-critical-illness.md`.

The wording decides the effect. An AI mammography tool finds more invasive cancer, which is covered, and more
cancer in situ, which is not.

## Decision 1 — two published definitions, paraphrased

- `config/critical_illness_definitions.yaml` holds what each condition turns on, and what is not covered, in
  the UK (ABI) and Canadian (CLHIA) definitions, with the version and page.
- It is a short paraphrase. Both guides are other organisations' texts.
- Six conditions to start: cancer, heart attack, stroke, coronary bypass, heart valve and aorta. Each needs an
  entry from both sources, or the file is refused.

## Decision 2 — one judgement for each device, condition and mechanism

`config/critical_illness_seed.yaml` holds the judgements. `ci_mechanism` says how the device matters:
`finds_disease`, `supplies_evidence`, `sets_severity`, `steers_treatment` or `finds_precursor`.

- **The mechanism is part of the key.** One tool can find a covered cancer and an uncovered precursor.
- **So rows are not devices.** Any total must count distinct submission numbers.
- A refusal is recorded too, as `relevant: false` with a reason. It names no mechanism, and cannot sit beside a
  relevant entry for the same device and condition.
- A device with no entry has not been judged. That is never "not relevant".

## Decision 3 — no expected effect on claims

More, fewer or earlier claims is an actuarial judgement that no FDA document supports. There is no field for
it, and the loader refuses unknown fields.

## Decision 4 — only the maintainer confirms

As in ADR 0031: an agent may draft an entry, marked `unreviewed`. A confirmed one names its reviewer and date.

## Consequences

- Judgements will go to a table of their own, `silver_critical_illness_evidence`. `silver_evidence` has one
  row for each device, and several rows would multiply every join that reads it.
- The seed starts empty. Nothing reads it until the candidates report, and no table is written until the mart.
- A new condition needs a change to the code and two definitions.

## Alternatives considered

- **A flag on the mortality mart.** Rejected: most of these devices do not belong in it.
- **One judgement for each device and condition.** Rejected: it cannot hold the mammography case.
- **Storing the full wording.** Rejected: it is not ours to copy, and a page reference is enough to check.
