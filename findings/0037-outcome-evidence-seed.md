# 0037 — The first outcome studies, drafted for review

**Checked 2027-01-01** in a Claude Code session on the maintainer's Mac, against PubMed and PubMed
Central, and on a **copy** of the lakehouse. Design:
[ADR 0031](../docs/adr/0031-curated-outcome-evidence.md).

**13 of the 14 entries are confirmed**, by Jonathan Crawford on 2027-01-01. The Epic 11-hospital study
(`42932707`) stays unreviewed. What sets it apart is that a published summary says the score was modified
locally, which only the full paper can settle: the study may not describe the score as Epic supplies it.
Having read only the abstract is not the reason by itself. `35452010` and `41949621` were also checked
against the abstract only, and the maintainer confirmed both. The entries come from 12 papers and cover 10 devices.

On a copy, `build-mart` then reads `recorded` for 10 devices and `none recorded` for 42.

## What the studies say

| Product | Does using it change outcomes? | Does it predict them? |
|---|---|---|
| eCART | 1 before-and-after study: mortality 8.8% vs 13.9%, but it also fell in patients the score was not used for. Earlier version | 2 studies, cleared version: AUROC 0.895 and 0.828 |
| Epic Deterioration Index | 3 studies: lower mortality (odds ratio 0.82); fewer escalations but no significant fall in mortality; no difference in a small pilot. All earlier versions | 1 study (AUROC 0.808, below NEWS) and 1 review (0.79) |
| Hypotension Prediction Index | 1 randomised trial: no significant difference. 1 review: no convincing reduction | None |
| HeartFlow FFR-CT | 1 randomised trial: fewer needless catheterisations; deaths and heart attacks not reduced | 1 study: the lowest values (0.50 or less) go with more cardiovascular deaths |
| Rothman Index | None | 1 study: AUROC 0.828, level with NEWS |
| Cleerly Labs | None | 1 study: AUC 0.81 with the AI measures added to the usual reading, 0.79 without |

**No study here shows that the cleared version of a device lowers mortality.** The two that report lower
mortality are not randomised. Both tested an earlier version; for the Epic study that is inferred from dates.

## Worth checking when you review

- **Three entries were checked against the abstract only**, because the full text is not open: `35452010`,
  `42932707` and `41949621`. `42932707` does not show funding.
- **Nine entries were corrected on 2027-01-01** at the maintainer's request, and checked again. Two papers
  refused automated download in that check, so parts of them rest on an earlier reading. Claude read both in
  full text in a separate session; the maintainer did not:
  - `39746186` (Las Palmas repository): the 958 randomised and 41 excluded, the 20.7% with a finger cuff, and
    the HemoSphere platform. Passages in search results agree with the rest.
  - `40865929` (`PMC12390366`): passages in search results confirm the ordinal model. The results match the
    abstract.
- **HeartFlow's abstract and Table 2 disagree** (`42770221`). The abstract ties the hazard ratio of 1.49 for
  death from any cause to values of 0.5 or less. Table 2 and the Results give it for 0.51 to 0.70; at 0.50 or
  less it is 1.43 (0.91 to 2.27), which is not significant. The entry follows Table 2.
- **Cleerly:** the study is attached to `K190868`, `K202280` and `K242338`. FDA's Summaries say the
  algorithms did not change between them. `K261210` is left out: it is a separate module, cleared after the
  study was published.
- **Epic:** all five read `earlier`, though no study names a version. `38526472` and `40865929` describe an
  ordinal regression model, while FDA's Summary for `K260008` describes a LightGBM model with 195 inputs. For
  `42932707`, `39405061` and `41917292`, `earlier` is inferred from dates.
- **HeartFlow:** `earlier` is inferred from dates. Neither study tested the plaque analysis, which is why
  the two devices are in the mart.
- **The Epic review overlaps the Yale comparison** (`39405061`), which supplies 362,926 of its 542,983
  encounters. Reviews are counted apart for this reason.
- **The Hypotension Prediction Index review cannot include the large trial:** it has 978 patients in all, and
  the trial has 917.
- `39405061` has a published correction, to an author's name only.

## Checks, on the copy

- `build-mart` writes 52 rows, and every earlier column is unchanged. The 95 leads are identical and `monitor`
  appended nothing. `inspect` exits 0.
- **Trial with every entry confirmed:** 10 devices read `recorded`. A wrong device number is listed as a
  warning. Going back to the real file restores the first result.
- `build-safety` gives the same counts, and all 121 decided recall links carry their source.

## How to confirm an entry

1. Open the paper by its `pmid`, and correct the entry if needed.
2. Set `review: confirmed`, and add `reviewer` and `reviewed_on`.
3. Run `uv run registry build-mart`, then `uv run registry inspect`.
