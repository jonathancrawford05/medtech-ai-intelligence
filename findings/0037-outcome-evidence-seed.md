# 0037 — The first outcome studies, drafted for review

**Checked 2027-01-01** in a Claude Code session on the maintainer's Mac, against PubMed and PubMed
Central, and on a **copy** of the lakehouse. Design:
[ADR 0031](../docs/adr/0031-curated-outcome-evidence.md).

**All 14 entries are unreviewed**, so the mart reads `none recorded` for all 52 devices. They come from
12 papers and cover 9 devices.

## What the studies say

| Product | Does using it change outcomes? | Does it predict them? |
|---|---|---|
| eCART | 1 before-and-after study: mortality 8.8% vs 13.9%, but it also fell in untreated patients. Earlier version | 2 studies, cleared version: AUROC 0.895 and 0.828 |
| Epic Deterioration Index | 3 studies: lower mortality (odds ratio 0.82); fewer escalations but no significant fall in mortality; no difference in a small pilot | 1 study (AUROC 0.808, below NEWS) and 1 review (0.79) |
| Hypotension Prediction Index | 1 randomised trial: no significant difference. 1 review: no convincing reduction | None |
| HeartFlow FFR-CT | 1 randomised trial: fewer needless catheterisations; deaths and heart attacks not reduced | 1 study: low values go with more deaths |
| Rothman Index | None | 1 study: AUROC 0.828, level with NEWS |
| Cleerly Labs | None | 1 study: AUC 0.81 vs 0.79 for the usual reading |

**No study here shows that the cleared version of a device lowers mortality.** The two that report lower
mortality are not randomised. One tested an earlier version, and the other names none.

## Worth checking when you review

- **Six entries were checked against the abstract only**, because the full text is not open: `35452010`,
  `42932707`, `40865929`, `39746186`, `41949621` and `41324522`. Two of these do not show funding.
- **Cleerly:** the study is attached to `K190868`, `K202280` and `K242338`. FDA's Summaries say the
  algorithms did not change between them. `K261210` is left out: it is a separate module, cleared after the
  study was published.
- **Epic:** no study names a version, so all five read `not_stated`.
- **HeartFlow:** `earlier` is inferred from dates. Neither study tested the plaque analysis, which is why
  the two devices are in the mart.
- **The Epic review overlaps the Yale comparison** (`39405061`), which supplies 362,926 of its 542,983
  patients. Reviews are counted apart for this reason.
- **The Hypotension Prediction Index review cannot include the large trial:** it has 978 patients in all, and
  the trial has 917.
- `39405061` has a published correction, to an author's name only.

## Checks, on the copy

- `build-mart` writes 52 rows, and every earlier column is unchanged. The 95 leads are identical and `monitor`
  appended nothing. `inspect` exits 0.
- **Trial with every entry confirmed:** 9 devices read `recorded`. A wrong device number is listed as a
  warning. Going back to the real file restores the first result.
- `build-safety` gives the same counts, and all 121 decided recall links carry their source.

## How to confirm an entry

1. Open the paper by its `pmid`, and correct the entry if needed.
2. Set `review: confirmed`, and add `reviewer` and `reviewed_on`.
3. Run `uv run registry build-mart`, then `uv run registry inspect`.
