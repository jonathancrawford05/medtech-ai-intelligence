# 0030 — The 22 plaque and calcium candidates, curated

**Verified 2026-12-30** in a Claude Code session on the maintainer's Mac. Each device's own
statement in `silver_intended_use` was read in full and judged against
[ADR 0024](../docs/adr/0024-mortality-relevance-type.md). The four readings that needed deciding are
[ADR 0027](../docs/adr/0027-reading-the-plaque-and-calcium-exception.md). Every judgement is
`llm_assisted`; none has had a human review. **The live mart was rebuilt
2026-12-31, after PR #33.**

**Result: 20 confirmed, all `risk_marker`, and 2 negatives.** None gives the likelihood of an
event, so none is `event_prediction`.

## Decisions

| Submission | Device | Decision | Type | Deciding phrase |
|---|---|---|---|---|
| `K172983` | HealthCCS (2018) | confirmed | `risk_marker` | "evaluate calcified plaques in the coronary arteries … total risk category of coronary calcium" |
| `K210085` | HealthCCSng (2021) | confirmed | `risk_marker` | "an estimated coronary artery calcium detection category" |
| `K241440` | HealthCCSng (2024) | confirmed | `risk_marker` | "an exact calcium score and a four coronary artery calcium detection category output" |
| `K231631` | BriefCase-Quantification | confirmed | `risk_marker` | "a four-category Coronary Artery Calcification (CAC) of plaques" |
| `K233211` | AVIEW CAC (Mar 2024) | confirmed | `risk_marker` | "quantitative analysis of calcified plaques in the coronary arteries" |
| `K243696` | AVIEW CAC (2025) | confirmed | `risk_marker` | "quantitative analysis of calcified plaques in the coronary arteries" |
| `K213725` | CardIQ Suite (2022) | confirmed | `risk_marker` | "calcium scoring … to evaluate calcified plaques in the coronary arteries" |
| `K233731` | CardIQ Suite (2024) | confirmed | `risk_marker` | "calcium scoring … to evaluate calcified plaques in the coronary arteries" |
| `K243672` | CardIQ Suite (2025) | confirmed | `risk_marker` | "calcium scoring … to evaluate calcified plaques in the coronary arteries" |
| `K242781` | cvi42 Software Application | confirmed | `risk_marker` | "quantitative measurements of calcified plaques in the coronary arteries (calcium scoring)" |
| `K251027` | cvi42 Coronary Plaque | confirmed | `risk_marker` | "qualitative and quantitative assessment … presence and extent of coronary plaques" |
| `K243038` | Salix Central | confirmed | `risk_marker` | "quantitative assessment of physician- identified coronary plaques" |
| `K251837` | Salix Coronary Plaque | confirmed | `risk_marker` | "quantification and characterization of coronary plaques" |
| `K190868` | Cleerly Labs (2019) | confirmed | `risk_marker` | "determining the presence and extent of coronary plaques" |
| `K202280` | Cleerly Labs v2.0 (2020) | confirmed | `risk_marker` | "determining the presence and extent of coronary plaques" |
| `K242338` | Cleerly LABS v2.0 (2025) | confirmed | `risk_marker` | "determining the presence and extent of coronary plaques" |
| `K212758` | Autoplaque | confirmed | `risk_marker` | "determining the presence and extent of coronary plaques" |
| `K242240` | CaRi-Plaque | confirmed | `risk_marker` | "determining the presence and extent of coronary plaques" |
| `K251656` | Careverse CoronaryDoc | confirmed | `risk_marker` | "determining the presence and extent of coronary plaques" |
| `K260497` | DEEPVESSEL Plaque | confirmed | `risk_marker` | "presence and extent of coronary plaques" |
| `K233209` | uOmnispace.CT | **negative** | – | "analysis of vascular stenosis, plaque and heart function … calculate the calcium score" (never says coronary plaque or calcium) |
| `K250288` | TeraRecon Cardiovascular.Calcification.CT | **negative** | – | "outputs a mask for calcium scoring systems to use for calculations" |

## Close calls, for a human reviewer

- **Is "presence and extent" a measurement? (7 devices)** `K190868`, `K202280`, `K242338`,
  `K212758`, `K242240`, `K251656`, `K260497`. Confirmed, because extent is how much there is.
  The other reading is that they only help diagnose coronary artery disease, which stays
  out. They stand or fall together.
- **`K233211`, `K243696` AVIEW CAC: marker or prediction?** They also "provide risk
  stratification based on calcium score, gender, and age". The statement does not say risk of
  what, and the output is a percentile, so `risk_marker`.
- **`K172983` HealthCCS: marker or prediction?** It gives an "Agatston-equivalent risk score",
  but the risk it names is coronary artery disease, a condition.
- **`K233209` uOmnispace.CT: negative or marker?** A calcium score is nearly always coronary, but
  the statement never says so, and it is one of thirteen applications. **Added after review of
  PR #32:** the Summary does show the score is coronary. Its Note 4 (p21) says the device compares
  its Agatston score with a published distribution of coronary artery calcium (MESA). ADR 0024
  needs the claim in the intended use, so the negative stands.
- **`K250288` TeraRecon: negative or marker?** It marks calcified coronary plaque, but another
  system does the scoring. Its Summary (p7) says it "does not output Agatston scores".

## Versions of the same product

| Product | Submissions here | Already in the seed | Decided alike? |
|---|---|---|---|
| Cleerly | `K190868`, `K202280`, `K242338` (Labs) | `K261210` Plaque: `risk_marker`; `K231335` ISCHEMIA: negative | Labs and Plaque yes. ISCHEMIA is a different product: it detects likely ischemia and measures no plaque. |
| CardIQ Suite | `K213725`, `K233731`, `K243672` | `K253770`: `risk_marker` | Yes. The calcium-scoring claim is the same. |
| HealthCCS / HealthCCSng | `K172983`, `K210085`, `K241440` | – | Yes. The output changes (4 categories, 3 categories, exact score plus 4), the decision does not. |
| AVIEW CAC | `K233211`, `K243696` | – | Yes. Same statement. |
| cvi42 | `K242781`, `K251027` | – | Yes, on different functions: calcium scoring, and plaque assessment. |
| Salix | `K243038`, `K251837` | – | Yes. |
| DEEPVESSEL | `K260497` (Plaque) | `K213657` FFR: negative | No. Different products: FFR estimates blood flow, which ADR 0024 keeps out. |

BriefCase-Quantification, Autoplaque, CaRi-Plaque, Careverse CoronaryDoc, uOmnispace.CT and
TeraRecon have one submission each here. **No product has versions decided differently.**

## What the checks showed

- **22 / 22 excerpts are verbatim** in the stored statement, by script (below), with only
  whitespace collapsed. The source URLs match too.
- **Reading errors in the stored text are kept**, because the excerpt is what the pipeline
  read: "A VIEW CAC" and "Chest er scans" (`K233211`), "CardlQ" (`K213725`, `K233731`). The notes
  say so.
- **Rehearsal on a copy:** `build-mart` goes from 15 to 35 rows: 24 `risk_marker`, 10
  `event_prediction`, 1 `acute_event_detection`. `keyword_disagrees` is 0 / 35. None of the 22 has
  an LLM figure. The live lakehouse's files were identical before and after.
- **All 22 are gone from `curation-candidates`**, which now lists 5: Xeleris V (`K201103`) and four
  Tissue of Origin tests.
- **Stage 1 now flags 3 of 124 negatives** (was 1 of 122): `K233209` and `K250288` say "plaque".
  That is expected. Stage 1 finds leads, and these were leads.

The seed holds **159 judgements: 35 confirmed, 124 negatives**.

## Still open

- ~~Rebuild the live mart~~ — done 2026-12-31, together with finding 0031's devices: 50 rows.
- ~~The calcium devices stage 1 misses (finding 0027), and the stage-1 keywords~~ — done in
  [finding 0031](0031-stage-1-coronary-calcium.md).
- ~~`registry inspect` does not count the mart by type~~ — done in finding 0031.

## How to re-check

```bash
uv run pytest -q tests/test_mortality_seed.py tests/test_curation_candidates.py
```

The verbatim check, where the lakehouse is:

```python
import re
from registry import tables
from registry.config.settings import get_settings
from registry.spark_session import get_spark
from registry.transform import mortality_seed

s = get_settings()
rows = tables.read_table(get_spark(s), s, "silver_intended_use").collect()
stored = {r["submission_number"]: r["intended_use_text"] for r in rows}
flat = lambda x: re.sub(r"\s+", " ", x).strip()
ids = """K260497 K251027 K250288 K251656 K251837 K243672 K243038 K242338 K242240 K243696
K242781 K241440 K233731 K233209 K233211 K231631 K212758 K213725 K210085 K202280 K190868
K172983""".split()
seed = {r.submission_number: r.intended_use_text for r in mortality_seed.load(s)}
print(sum(flat(seed[k]) in flat(stored[k]) for k in ids), "of", len(ids))
```
