# 0025 — A difference between two sensitivities is not a sensitivity

**Status:** Accepted · **Date:** 2026-12-30
**Relates to:** amends [ADR 0022](0022-llm-assisted-evidence-extraction.md) Decision 4 (adds one rule); [ADR 0023](0023-shipping-llm-performance-figures.md) · [finding 0028](../../findings/0028-difference-filed-as-sensitivity.md)

## Context

The gold mart gave HeartFlow `K250902` a sensitivity of 0.151. Its Summary says the
"plaque localization sensitivity superiority compared to … (predicate) … was 0.151":
how much better it is than the predicate. The model filed that as a sensitivity. Every
check passed, because the quote is real, holds the number and names the measure. ADR 0022
says its checks cannot see a correctly quoted figure that means something else. This is
one kind they can see, because the sentence says so.

## Decision 1 — a new rejecting rule, `is_difference`

`llm_extraction/checks.py` rejects a sensitivity or specificity whose quote gives the
figure as a difference, a change, or a superiority / non-inferiority margin. It is a check
(`CHECKS_VERSION` `4d.3`), not a selection rule. The row stays in `silver_llm_evidence`
with `accepted = false`, and `build-performance` never sees it. `perf.3` is unchanged.

## Decision 2 — the words that govern the figure decide, not the whole quote

One sentence can give a sensitivity and its distance from another. So the rule reads the
clause around the figure itself:

| Rejected | Kept |
|---|---|
| "sensitivity superiority … was **0.151**" | "improved from **49.8%** to **63.0%**" |
| "increased by **0.076**", "by **14** points" | "an increase to **0.980** from **0.974**" |
| "difference … was **+9.0%**" | "improvement over the average reader's specificity of **77.3%**" |
| "increase (**24%**) in specificity" | "**94.74%** …, which is higher than the performance goal" |
| "non-inferiority margin delta = **0.05**" | "no difference in sensitivity (**92%** in both groups)" |
| | "sensitivity for detecting a reduction in ejection fraction was **92%**" |

The rule names no device. A label that names a difference is enough on its own.

## Decision 3 — sensitivity and specificity only

They are the two measures that ship (ADR 0023). For others a difference can be the
measure (`mean_difference`). Extend the rule when another measure ships.

## Consequences

- On every stored answer it changes one shipped figure: `K250902` loses its sensitivity.
  Its fields become None ("not established"), never False.
- When the wording is ambiguous the rule leans towards rejecting: a missing figure is
  visible and recoverable in silver, a wrong one is read as fact. Two loose wordings are
  therefore rejected even when the figure is real: "92% higher than the 80% goal" (no comma)
  and "improvement in sensitivity and specificity was 92%".
- It reads English phrasing. An unsigned number in a "Difference" column of a table is
  not caught, nor is a difference the quote never calls one.
- After a change to the checks, run `build-evidence` → `build-performance` →
  `build-mart`. No model call is needed.

## Alternatives considered

- **Reject any quote with a comparison word.** Rejected: Summaries often give a real
  figure beside "exceeded the 80% goal" or "improved from … to …".
- **A minimum plausible sensitivity.** Rejected: `K200717` really reports 21.4%, and a
  difference can be large.
- **Ask the model whether the figure is a difference.** Rejected: it needs a new prompt
  and a re-run, and the model is never the judge of its own answer (ADR 0022).
- **An exception for `K250902`.** Rejected: the next such device would ship wrong.
