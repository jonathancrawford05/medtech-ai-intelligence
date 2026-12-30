# 0026 — A label cannot vouch for a quote that names the other measure

**Status:** Accepted · **Date:** 2026-12-30
**Relates to:** amends [ADR 0022](0022-llm-assisted-evidence-extraction.md) Decision 4 (adds one rule), after [ADR 0025](0025-a-difference-is-not-a-measure.md); [ADR 0023](0023-shipping-llm-performance-figures.md) · [finding 0029](../../findings/0029-other-measure-quoted-and-ghi.md)

## Context

`measure_not_named` accepts a metric when the quote **or** the label names it. The label
is there for bare table rows ("2% 0.558 0.992"), whose quote names nothing.

`K252284` shipped a specificity of 90.0% whose stored quote is "Sensitivity 90.0% …", the
row above. The label said "Specificity", so it passed. The value happens to be right,
because the two rows show the same figure. The evidence shown for it is not (PR #30
review).

## Decision

For sensitivity and specificity, a quote that names only the other of the two is rejected
as `other_measure_quoted` (`CHECKS_VERSION` `4d.4`), whatever the label says. A quote that
names both, or neither, is judged as before. The abbreviations "Se", "Sens", "Sp" and
"Spec" count as naming the right measure, so they only ever save a quote.

## Consequences

- One shipped figure changes over every stored answer: `K252284` loses its specificity
  and keeps its sensitivity. A right value is lost, because nothing stored supports it.
  A new extraction that quotes the right row would bring it back.
- The rejected row stays in `silver_llm_evidence`.
- Only these two measures are covered. They ship, and they are the pair that sits in
  neighbouring rows.

## Alternatives considered

- **Repair the quote** by finding the right row on the page. Rejected: the checks judge
  what the model proposed and never write evidence themselves.
- **Keep the value and flag it for review.** Rejected: the mart would still show a quote
  that contradicts its figure.
- **Never let the label name the measure.** Rejected: bare table rows are right in the
  gold set.
