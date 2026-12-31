# 0032 — More coronary calcium wordings, and two CAC leads curated

**Verified 2026-12-31** in a Claude Code session on the maintainer's Mac. Follows the P3 in the
PR #33 review and the open items of [finding 0031](0031-stage-1-coronary-calcium.md). Both
judgements are `llm_assisted`. **The live mart does not have them yet.**

## Stage 1: wordings added

| Now flagged | Example |
|---|---|
| A named artery between "calcification" and "coronary" | "calcification in the left main coronary artery" |
| Coronary and another site sharing the noun | "coronary artery and aortic calcification" |
| Vessels as well as arteries | "coronary vessel calcification" |

**Re-measured over the 1,634 stored statements: nothing gained, nothing lost (66 flagged, as
before).** The tags on all 1,709 devices and the 95 recorded leads are the same too. The wordings
are for devices still to come, as the review said.

Text where the calcium is somewhere else still does not flag: "the coronary arteries and valve
calcification", "calcification in the left ventricle and coronary arteries". So "and" counts only
after the singular ("coronary artery and …").

**Known gap:** a list of three or more sites, such as "coronary, aortic and valve calcification".

## Two leads curated

| Submission | Device | Decision | Type | Deciding phrase |
|---|---|---|---|---|
| `K201710` | AVIEW LCS | confirmed | `risk_marker` | "Characterizations include … CAC score and LAA analysis" |
| `K230112` | CAC Software (Imbio) | confirmed | `risk_marker` | "Agatston score, arterial age, and calcified lesion mass and volume metrics … individual coronary artery level" |

- **`K201710` is a close call.** The statement never spells out CAC (coronary artery calcium). The
  Summary (p6, p12) also says the device *displays* a score that AVIEW (`K200714`) analyzed. It is
  confirmed because the statement lists the score among the device's own characterizations, and
  [ADR 0027](../docs/adr/0027-reading-the-plaque-and-calcium-exception.md) judges by the statement.
  To read rule 3 ("the device itself must give the measure") as "must compute it" would make
  this a negative.
- **`K230112` was read from its PDF.** The stored statement is a fragment of the comparison table on
  pages 5–6. The statement is on page 3, a Form 3881, and was checked on the page image. The
  downloaded file has the same SHA-256 as the one the registry read.
- **Versions.** AVIEW LCS has an earlier version, `K193220`, whose statement has no CAC score. It is not
  curated. The AVIEW and AVIEW CAC versions in the seed are all `risk_marker`. Imbio CAC Software has
  one submission.

The seed holds **180 judgements: 52 confirmed, 128 negatives**.

## What the checks showed

- **Verbatim, by script:** `K201710` in its stored statement; `K230112` in the text of page 3 of its
  PDF (`bronze_summary_documents`), and, as expected, not in its stored statement.
- **Rehearsal on a copy:** `build-mart` writes 52 rows: 41 `risk_marker`, 10 `event_prediction`, 1
  `acute_event_detection`. `keyword_disagrees` is 0 / 52. `monitor` appended nothing, and the 95 leads
  hash the same before and after. The live lakehouse did not change.
- **`curation-candidates` lists 6:** `K191585` (the false alarm of finding 0031), Xeleris V and four
  Tissue of Origin tests.

## Still open

- Rebuild the live mart after merge: `uv run registry build-mart` (50 rows become 52).
- Fix the intended-use reader for `K230112`: it took "see below" in a table for the statement.
- Dismiss `K191585`, or curate it from the device's own part of its statement.
