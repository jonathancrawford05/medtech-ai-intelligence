# 0029 — PR #30 review follow-up: a wrong quote behind a figure, and GHI curated

**Verified 2026-12-30** in a Claude Code session on the maintainer's Mac, over every
stored LLM answer and on a copy of the lakehouse. **Updated
2026-12-30:** the live tables were rebuilt after merge, with the counts expected below.

## Every shipped figure that changes

All 89 stored answers were re-checked (539 values).

| Device | Figure | Before | After | Quote it was shipped with (Summary p7) |
|---|---|---|---|---|
| `K252284` eMurmur Heart AI | specificity | 0.90 | None | "Sensitivity 90.0% (78.8%-95.9%) 86.7% (74.9%-93.7%)" |

**That is the only one.** Its sensitivity (0.90) stays. The Summary's own specificity row
also says 90.0%, so the value was right and its evidence wrong
([ADR 0026](../docs/adr/0026-a-quote-must-not-name-the-other-measure.md)). `K252284` is not
a curated device, so the mart's figures do not change.

## Two more wordings of a change

The PR #30 review found that `is_difference` ([ADR 0025](../docs/adr/0025-a-difference-is-not-a-measure.md))
missed "change in sensitivity was 1.9%" and "Sensitivity improved 5% compared with unaided
reading". Both are now rejected. "Change" counts only when it is a measure's change, so
"after the software changes sensitivity was 92%" is kept, and so is "improved 88% to 92%".

No stored answer uses either wording. The sweep of finding 0028 was repeated over 16,158
numbers in the stored Summaries: the same 158 are rejected.

## `K231038` Global Hypoperfusion Index: `event_prediction`

> The Global Hypoperfusion Index (GHI) algorithm provides the clinician with physiological
> insight into a patient's likelihood of future hemodynamic instability. The GHI algorithm
> provides the risk of a global hypoperfusion event (defined as SvO2 ≤ 60% for at least 1
> minute) occurring in the next 10-15 minutes.

- **Verbatim** in `silver_intended_use` (Summary p5). Form FDA 3881 (p3) has no usable text
  layer; it was read by eye and says the same.
- **Why:** it gives the risk of an acute event within minutes, like Acumen HPI (`K183646`)
  and CLEWICU (`K200717`), both already `event_prediction`.
- `review_method` is `llm_assisted`. The LLM pass has not read this device, so it has no
  figures.

The seed now holds **137 judgements: 15 confirmed, 122 negatives**. All 15 confirmed
excerpts are verbatim, and stage 1 agrees with every one.

## Rehearsal on a copy

| | Before | After |
|---|---|---|
| evidence rows | 539 | 539 |
| devices with a figure | 14 of 56 | 14 of 56 |
| sensitivity / specificity | 14 / 14 | 14 / 13 |
| mart rows | 14 | 15 |

The live lakehouse's files were identical before and after.

## To do

- [x] After merge, on the Mac (done 2026-12-30: 14 / 13, 15 rows):

  ```bash
  uv run registry build-evidence
  uv run registry build-performance -v     # expect sensitivity 14, specificity 13
  uv run registry build-mart               # expect 15 rows
  ```

## How to re-check

```bash
uv run pytest -q tests/test_llm_checks.py -k "Difference or OtherMeasure"
uv run pytest -q tests/test_mortality_seed.py
```
