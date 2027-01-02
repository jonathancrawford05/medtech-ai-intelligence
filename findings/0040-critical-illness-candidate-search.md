# 0040 — The critical illness candidate search, measured

**Checked 2027-01-02** in a Claude Code session on the maintainer's Mac, on a **copy** of the live tables.
The command is `registry ci-candidates` ([ADR 0033](../docs/adr/0033-critical-illness-judgements.md)).

**389 candidates, for 354 of 1,709 devices.** They are devices to read. None has been judged.

| Condition | Candidates | Decided 2024 to 2026 | By product code | By terms | Of those, false |
|---|---|---|---|---|---|
| `cancer` | 190 | 101 | 78 | 112 | 31 (28%) |
| `heart_attack` | 5 | 3 | 0 | 5 | 4 |
| `stroke` | 82 | 32 | 0 | 82 | 2 (2%) |
| `coronary_bypass` | 58 | 30 | 14 | 44 | 3 (7%) |
| `heart_valve` | 25 | 22 | 0 | 25 | 6 (24%) |
| `aorta` | 29 | 20 | 0 | 29 | 7 (24%) |
| **All** | **389** | | **92** | **297** | **53 (18%)** |

354 is also the count in the plan's own rough search. That is chance: the conditions and terms differ.

## Almost nothing here concerns heart attack

Four of the five name it only as a patient group. That leaves one, `K180432` AI-ECG Platform. So the first batch will
be cancer and stroke. Either heart attack tools are not on the FDA's AI list, or their statements use
other words.

## How "false" was counted

An agent read the matched sentence of each of the 297 term matches. A match is false when the sentence does
not tie the device to the condition: a patient group, an image the device cannot handle, a viewer that
shows mammograms, or anatomy only. **This is not a judgement of relevance**, and a second reader would move some.

- The 92 product-code matches were not read one by one.
- Two groups were **not** counted as false, and will mostly be refused: 21 CT scanners that may be used for
  lung cancer screening, and 13 tools that measure breast density.

## What it leaves out, and says so

- **57 devices set aside by product code**, for 61 device and condition pairs: radiotherapy, PET and MRI scanners, and
  surgical navigation.
- **48 pairs that use a term only to rule it out**, such as "not intended for mammography".
- **98 devices with no statement to search**, listed by name. Some clearly bear on cancer: `DEN230008`
  DermaSensor, `P090012` MelaFind, `DEN240068` ArteraAI Prostate, `P250029` SimpleScreen CRC. `DEN170073` ContaCT
  looks for strokes. **Read this list by hand in step 3.** Use `--limit 100` to see all of it.

## Does it find what it should?

32 devices were picked by product name before any term was written. The first draft of the terms found 31. It missed
`K180161` Viz CTP, whose statement speaks only of brain perfusion, so those words were added. All 32 are now
in `tests/test_critical_illness_candidates.py`. The list has no heart attack device.

## How to re-check

```bash
uv run registry ci-candidates --csv candidates-ci.csv
uv run pytest -q tests/test_critical_illness_candidates.py
```
