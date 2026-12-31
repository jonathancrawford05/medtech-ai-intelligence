# 0028 — Recalls and adverse events: a number is not enough, and none found is not safe

**Status:** Accepted; **Decision 2 amended by [0029](0029-a-product-code-alone-is-not-agreement.md)** (a product code alone is not enough); **Decisions 2 and 3 amended by [0030](0030-decisions-on-links-waiting-for-review.md)** (a person's decision wins; `rejected`) · **Date:** 2026-12-31
**Relates to:** Issue 5 stage A; [ADR 0010](0010-openfda-client.md) (the client, whose cache this does not use), [ADR 0013](0013-openfda-enrichment-architecture.md), [ADR 0014](0014-gold-mortality-mart.md) · [finding 0033](../../findings/0033-recalls-and-adverse-events.md)

## Context

openFDA publishes device recalls and adverse-event reports. Both name devices by submission
number, typed by hand, and the number is sometimes another company's: all three reports naming
Siemens' `K183268` are about an Arthrex implant. Both change after they are published. Neither says
how many devices are in use.

## Decision 1 — one bronze table, three silver tables

| Table | One row per | Written |
|---|---|---|
| `bronze_openfda_safety` | pull: a bulk file, or one device's event search | append |
| `silver_device_recalls` | device and recall number | rebuilt |
| `silver_device_events` | device and report | rebuilt |
| `silver_device_safety` | device: status, dated counts | rebuilt |

- **A pull that finds nothing is still a row**, with its date and the devices it was asked about.
- `registry fetch-safety` uses the network; `registry build-safety` does not. A change to the link
  rule is measured offline, over stored records.
- **Recalls cover every silver device**, from the bulk file. It is 1.5 GB unzipped, so it is read as
  a stream and only recalls listing one of our numbers are kept.
- **Events cover the devices in `gold_mortality_relevant` only**, one search each.
- **The recall class** comes from the enforcement file, joining `product_res_number` to
  `recall_number`. No match means the class is unknown (`None`), not "unclassified".
- Not stored: the lists of every number sharing a product code, lot and serial numbers
  (`code_info`, 93% of a pull), and reporters' contact details.

## Decision 2 — the link rule

A link is `accepted` only when the source lists **the device's own number** and the **maker, brand or
product code** agrees. Everything else that shares a number is kept as `needs_review`. Every row has
`link_method`, `link_status`, `link_agrees_on` and the number as written.

| `link_method` | Meaning | Can be accepted |
|---|---|---|
| `k_number` | the device's own K or DEN number | yes |
| `pma_number` | the device's own PMA number, supplement included | yes |
| `pma_base` | the same PMA, but another supplement or none stated | **no** |

- **Why `pma_base` never is.** A PMA covers a product family, so maker and product code agree
  whichever product a record is about. `P980016/S939` is a 2025 Medtronic defibrillator. Its base
  number brings in 115 recall items, the oldest from 2004.
- **Maker** agrees when both names resolve to one company in `config/company_aliases.yaml`, or start
  with the same word (two words when the first is common, such as "Medical").
- **Brand** agrees when one of the device's names appears whole in the other text, or the reverse.
  It only supports a number match. Nothing is linked by brand alone.
- **A report whose number field cannot be read** (two numbers in it, for example) goes to review.
- **A recall or event dated before the clearance keeps its status** and is marked
  `predates_clearance`. The counts show these separately.

## Decision 3 — counts, never rates

- No column is a rate, because no source gives the number of devices in use.
- `recalls_status` and `events_status` are `not_checked`, `none_found`, `needs_review_only` or
  `linked`. A count is `None` when not checked, and 0 only with the date of the search.
- Links needing review are counted apart from accepted ones.
- One recall can list several devices, so totals count distinct recall numbers, never rows.
- `registry inspect` prints that a report is an allegation, and that none found is not evidence that
  a device is safe.

## Decision 4 — refresh every week, whole, or fail

- Every pull is complete and replaces the last one in silver. Bronze keeps the earlier ones.
- **The openFDA cache is not used.** It never expires.
- **A partial read raises and stores nothing.** The records read must equal openFDA's own total, or
  the index's count for a bulk file. Any refusal other than openFDA's `NOT_FOUND` also raises.
- A search matching more than paging can reach (about 25,000) raises too. No confirmed device is
  near that.
- In the weekly run both steps come after `monitor`, so an openFDA outage cannot cost a week's leads.

## Consequences

- About 390 MB is downloaded each week, in about 30 seconds. Each pull adds under 1 MB to bronze.
- PMA supplements will nearly always need review. Six devices have only such links today, or one
  where nothing agrees.
- A device newly added to the list, or newly confirmed, reads `not_checked` until the next pull.
- Nothing here feeds the mart or the leads.

## Alternatives considered

- **Accept on the number alone.** Rejected: it gives AI-Rad Companion three implant failures.
- **Accept `pma_base` when the maker agrees.** Rejected: it gives one 2025 device a family's recalls
  since 2004.
- **Drop links that fail the rule.** Rejected: `P950009`'s recall is probably real (BD wrote its name
  differently), and a dropped row cannot be reviewed.
- **Search recalls per device through the API.** Rejected: about 1,700 searches in place of two
  downloads.
- **Store only what changed.** Rejected: an unchanged pull is what shows a device was checked.
