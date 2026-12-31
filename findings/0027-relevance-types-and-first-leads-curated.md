# 0027 — Relevance types on the confirmed devices, and three of the first leads curated

**Verified 2026-12-29** in a Claude Code session on the maintainer's Mac: each confirmed
excerpt was compared with the device's own statement in `silver_intended_use`, and
`build-mart` was rehearsed on a copy of the lakehouse. **Updated 2026-12-30:** the live mart was
rebuilt after merge (14 rows, all typed).
Every judgement here is `llm_assisted`; none has had a human review.

## The types ([ADR 0024](../docs/adr/0024-mortality-relevance-type.md))

| Submission | Device | Type | Why |
|---|---|---|---|
| K172959 | Rothman Index | `event_prediction` | Index based on "aggregate statistical mortality risk" |
| K183370 | Rothman Index, mobile | `event_prediction` | Same index |
| K183646 | Acumen HPI | `event_prediction` | "likelihood of future hypotensive events" |
| K200717 | CLEWICU | `event_prediction` | "likelihood of future hemodynamic instability" |
| K233216 | CLEWICU, updated | `event_prediction` | Same claim |
| K212219 | AHI System | `event_prediction` | Detects instability now, and gives the "likelihood of a future episode of HI" |
| K233249 | APPRAISE-HRI | `event_prediction` | Stratifies casualties by hemorrhage risk |
| K233253 | eCART | `event_prediction` | Risk of "death or ICU transfer" |
| K242967 | Loss of Pulse Detection | `acute_event_detection` | Identifies "loss of pulse events" as they happen |
| K213857 | HeartFlow Analysis | `risk_marker` | "plaque identification and characterization" |
| K250902 | HeartFlow Analysis | `risk_marker` | "plaque localization and characterization" |
| **K260008** | Epic Deterioration Index Version 2 | `event_prediction` | Risk of deterioration, defined to include "mortality" |
| **K261210** | Cleerly Plaque | `risk_marker` | "quantifying coronary plaque"; no outcome claim |
| **K253770** | CardIQ Suite | `risk_marker` | Coronary calcium scoring; "may aid" prognosis, but outputs no risk |

The three in bold are new, from the leads in
[finding 0026](0026-december-list-update-and-run-order.md). The seed now holds 136
judgements: 14 confirmed, 122 negatives.

**Closest calls** (all three accepted by the maintainer, 2026-12-30):

- **K233249:** it assesses hemorrhage risk after an injury, so it could be read as detecting a
  bleed already under way. Its statement speaks only of risk.
- **K212219:** the first function is detection. ADR 0024 Decision 2 makes it a prediction.
- **K253770:** calcium scoring is one function of a general cardiac CT suite.

## What the checks showed

- **All 14 excerpts are verbatim** in the device's statement (apostrophe style aside), after
  one correction. **K212219** used to say "signs of hemodynamic instability". The Summary says
  "signs of hemodynamic stability or instability" in both places: the text layer of page 5, and
  page 3 (Form FDA 3881), which has no text layer and was read by eye on 2026-12-30. The seed
  now matches. The corrected phrase no longer contains the stage-1 term "hemodynamic
  instability", so the excerpt also quotes the next sentence, which defines it; otherwise
  the mart would show a keyword disagreement. The judgement and the type do not change.
- **No existing negative conflicts with the plaque and calcium rule.** Only `K231335` (Cleerly
  ISCHEMIA) mentions plaque, in a note about a different product.
- **Rehearsal on a copy:** `build-mart` over the old tables wrote 14 rows, each with a type,
  and `keyword_disagrees` 0 / 14.

## Not curated yet

**Next `event_prediction` candidate: `K231038`** (curated by
[finding 0029](0029-other-measure-quoted-and-ghi.md)), Global Hypoperfusion Index (GHI) Algorithm,
Edwards Lifesciences. Its statement (Summary p5) says it "provides the risk of a global
hypoperfusion event (defined as SvO2 ≤ 60% for at least 1 minute) occurring in the next 10-15
minutes". Finding 0012 left it out for want of a clean statement;
[finding 0022](0022-device-intended-use.md) has since supplied one. Trim the excerpt when
curating: the stored text runs on into the predicate comparison.

**22 coronary plaque and calcium candidates** from `registry curation-candidates` (curated by
[finding 0030](0030-plaque-and-calcium-candidates-curated.md): 20 markers, 2 negatives): `K260497`,
`K251027`, `K250288`, `K251656`, `K251837`, `K243672`, `K243038`, `K242338`, `K242240`,
`K243696`, `K242781`, `K241440`, `K233731`, `K233209`, `K233211`, `K231631`, `K212758`,
`K213725`, `K210085`, `K202280`, `K190868`, `K172983`.

**The report misses calcium tools.** Stage 1 has "plaque" but not "calcium" or "calcif…". A
search of the stored statements found 22 more uncurated devices that name both the heart and
calcium. They were found by keyword and have not been read closely:

- **Coronary calcium looks like a stated function (19):** `K240369`, `K242188`, `K250330`,
  `K260166`, `K260879`, `K254189`, `K223311`, `K252217`, `K214036`, `K200714`, `K230223`,
  `K221219`, `K222360`, `K252029`, `K183268`, `K201034`, `K243689`, `K192763`, `K213998`.
- **Structural-heart planning or general cardiac imaging, probably incidental (3):** `K260324`,
  `K242500`, `K191585`.

`K214036` and `K243689` (AVIEW) say they give "CAC risk based on age and gender", so they may
be more than markers.

## Still open

- ~~Rebuild the live mart~~ — done 2026-12-30.
- ~~Decide whether stage 1 should learn calcium terms~~ (done, and the 19 curated:
  [finding 0031](0031-stage-1-coronary-calcium.md)). That changes which leads are tagged
  `mortality_language`, so it needs its own measurement (as finding 0014 did).
- ~~`registry inspect` does not show the counts by type yet~~ (done, finding 0031).
- **A wrong shipped figure, found on the way** (fixed by [finding 0028](0028-difference-filed-as-sensitivity.md)): the mart gives `K250902` a
  sensitivity of 0.151. Its quote reads "plaque localization sensitivity superiority compared
  to Heartflow Analysis (predicate) … was 0.151", which is a difference from the predicate and
  not a sensitivity. It belongs with the checks of ADR 0022 and ADR 0023.

## How to re-check

```bash
uv run pytest -q tests/test_mortality_seed.py tests/test_schemas.py
uv run registry curation-candidates --limit 100      # Mac; the three new entries are gone
cp -Rp lakehouse /tmp/lake && REGISTRY_LAKEHOUSE_ROOT=/tmp/lake uv run registry build-mart
```
