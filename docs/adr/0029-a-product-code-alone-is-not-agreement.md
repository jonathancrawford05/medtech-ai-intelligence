# 0029 — A product code alone does not confirm a safety link

**Status:** Accepted · **Date:** 2026-12-31
**Relates to:** amends [ADR 0028](0028-recalls-and-adverse-events.md) Decision 2 (the link rule); the rest of 0028 stands · [finding 0034](../../findings/0034-product-code-alone-is-not-enough.md)

## Context

ADR 0028 accepts a recall or report when it lists the device's own number and the maker, brand
**or product code** agrees. Product codes are shared too widely for that: four of them (`QIH`,
`LLZ`, `IYN`, `JAK`) cover 732 of the 1,709 devices, and two devices picked at random share one
about 7% of the time. A mistyped number can agree by chance. Ten accepted links rested on the code
alone. The review of PR #35 raised it.

## Decision 1 — the maker or the brand must agree

- A link is `accepted` only when the source lists the device's own number **and the maker or the
  brand agrees**. A matching product code alone goes to `needs_review`.
- The product code is still compared and recorded in `link_agrees_on`, for the person reviewing.
- Unchanged: `pma_base` is never accepted, and nothing is dropped.

## Decision 2 — a different company name is settled in the alias file, with a source

- When a genuine link waits only because a company uses two names, the names go into
  `config/company_aliases.yaml`. The rule is not loosened.
- A name is added only after a primary source shows it is the same company, or a subsidiary. The
  source is recorded in a finding.
- **Buying a product is not being the same company.** `K170250` was cleared for SmartTarget Ltd and
  is now sold by Focalyx. An alias would merge two companies everywhere, so its recall stays in
  review.

## Decision 3 — more shared first words

`ai`, `intelligent`, `precision`, `quantitative`, `smart`, `surgical` and `xiamen` each start the
names of unrelated companies on the FDA list. With one of these, two words must agree.

## Consequences

- The rule alone moves ten links to review. The checked names bring nine back and accept one more,
  so the totals do not change ([finding 0034](../../findings/0034-product-code-alone-is-not-enough.md)).
- A recall by a company under a new name waits for review until someone checks the name.
- Aliases also change `applicant_resolved` in silver. That is never a movement, so it creates no
  leads.

## Alternatives considered

- **Accept on a rare product code.** Rejected: it needs a cut-off, and code sizes change every month.
- **Alias Focalyx to SmartTarget.** Rejected: see Decision 2.
- **Stop recording the product code.** Rejected: it helps the person who reviews the link.
