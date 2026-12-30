# 0028 — A difference from the predicate was shipped as a sensitivity

**Verified 2026-12-30** in a Claude Code session on the maintainer's Mac, over every
stored LLM answer and on a copy of the lakehouse. **Updated
2026-12-30:** the live tables were rebuilt after merge, with the counts expected below. Rule: [ADR 0025](../docs/adr/0025-a-difference-is-not-a-measure.md).

## Every shipped figure that changes

All 89 stored answers were re-checked (539 values, 89 of them a sensitivity or
specificity; prompts `4d.1`, `4d.2` and `4d.3`, all `qwen3:14b`). Only `4d.3` ships.

| Device | Figure | Before | After | Quote (Summary p12) |
|---|---|---|---|---|
| `K250902` HeartFlow Analysis | sensitivity | 0.151 | None | "Heartflow Analysis (subject) plaque algorithm's plaque localization sensitivity superiority compared to Heartflow Analysis (predicate) plaque algorithm at point-wise level sensitivity was 0.151 (Goal > 0, p<0.0001)." |

**That is the only one.** `K250902` had no other sensitivity or specificity, so
`reports_sensitivity_specificity` also goes from True to None. The same value is now
rejected in the `4d.1` and `4d.2` answers, which never ship. No other value changed status.

## Rehearsal on a copy

`build-evidence`, `build-performance`, `build-mart`:

| | Before | After |
|---|---|---|
| evidence rows | 539 | 539 |
| devices with a figure | 15 of 56 | 14 of 56 |
| mart rows | 14 | 14 |
| mart rows with a figure | 4 | 3 (`K242967`, `K233216`, `K200717`) |

The live lakehouse's files were identical before and after.

## Testing the rule beyond the stored answers

One bad figure is a thin basis for a general rule. So it was also run on **every number**
in a sentence naming sensitivity or specificity, across the text of all 1,634 stored
Summaries: 16,158 numbers.

- **158 rejected, in 48 documents.** All were read. They are differences, changes and
  margins, apart from a few numbers that are not a performance figure at all (a chart
  axis, a phone number, a limit of agreement).
- **The first draft wrongly rejected five real figures**, for example "improvement over
  the average reader's specificity of 77.3%" (`K253796`). Each is now a test.
- **Review of PR #30 found another kind:** a change that is what the device *detects*
  ("sensitivity for detecting a reduction in ejection fraction was 92%"). Fixed and tested;
  the 158 stayed the same.
- **Kept, though a difference:** unsigned numbers in a "Difference" table column
  (`K241232`), and "decreased marginally (-0.02" (`K243234`). Neither device has an LLM
  answer yet.

This sweep fed sentences to the rule directly. It measures the rule, not the model.

## Also done

- The live mart was rebuilt after PR #29 (2026-12-30): **14 rows, all with a relevance
  type** (9 `event_prediction`, 1 `acute_event_detection`, 4 `risk_marker`).

## To do

- [x] After merge, on the Mac (done 2026-12-30: 14 of 56, 14 rows, no sensitivity for `K250902`):

  ```bash
  uv run registry build-evidence
  uv run registry build-performance -v     # expect 14 of 56 with a figure
  uv run registry build-mart               # expect 14 rows, K250902 with no sensitivity
  ```

## How to re-check

```bash
uv run pytest -q tests/test_llm_checks.py -k Difference
```
