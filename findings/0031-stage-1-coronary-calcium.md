# 0031 — Stage 1 learns coronary calcium, and the 19 calcium devices are curated

**Verified 2026-12-30** in a Claude Code session on the maintainer's Mac. Each statement was read in
full from `silver_intended_use` and judged against
[ADR 0024](../docs/adr/0024-mortality-relevance-type.md) and
[ADR 0027](../docs/adr/0027-reading-the-plaque-and-calcium-exception.md). Every judgement is
`llm_assisted`; none has had a human review. **The live mart was
rebuilt 2026-12-31: 50 rows.**

**Result: 15 confirmed, all `risk_marker`, and 4 negatives.** The seed holds **178 judgements: 50
confirmed, 128 negatives**.

## The stage-1 rule

Stage 1 now flags calcium only when the text ties it to the coronary arteries: "coronary artery
calcium", "calcified lesions of the coronary arteries", "calcium volume in the coronary arteries",
or the acronym CAC. Measured over the 1,634 stored statements:

| Rule | Newly flagged | Of the 19 | Others |
|---|---|---|---|
| any word starting "calci" | 55 | 19 | 36, of which 33 name no coronary calcium |
| the chosen rule plus bare "calcium scoring" | 22 | 19 | 3 |
| **the chosen rule** | **18** | **15** | **3** |

- **The 15** are exactly the ones confirmed below.
- **The 3 others** are not in finding 0027's list of 19, and are not curated here:
  - `K201710` AVIEW LCS lists a "CAC score". A real lead.
  - `K230112` CAC Software (Imbio). A real lead: its Summary (p3) says it evaluates "calcified plaques
    in the coronary arteries". The stored statement is a broken fragment, so read the PDF.
  - `K191585` iNtuition-Structural Heart: **the one false alarm.** The matching words describe the
    predicate, 3mensio Workstation, which the stored text ran into.
- **No breast, valve, aortic, lung-nodule or dental tool is flagged.** Tests hold real phrases from
  each.
- **The 4 of the 19 it skips** say "calcium scoring" and never coronary. ADR 0027 makes such a
  statement a negative, so flagging it could only produce negatives.
- **On the curated devices:** confirmed ones missed, 0 of 50. Negatives flagged, 3 of 128 on the
  excerpt, the same three as before.

`curation-candidates` also treats "CAC" as naming the heart. Without that, `K201710` and `K230112`
would be flagged but never listed.

## Recorded leads do not change

`gold_device_leads` is append-only, and `monitor` skips a snapshot pair it has already recorded. On
the copy, `monitor` appended nothing and the 95 rows had the same hash before and after.
**Future** leads are tagged by the new rule. Over all 1,709 devices, 73 would carry
`mortality_language`, up from 55. One recorded lead, `K260879` (4DM), would be tagged if it were
detected today; its row stays as recorded.

## Decisions

| Submission | Device | Decision | Type | Deciding phrase |
|---|---|---|---|---|
| `K230223` | iCAC Device (2023) | confirmed | `risk_marker` | "estimating presence and quantity of coronary artery calcium" |
| `K240369` | CAC (gated) Algorithm (2024) | confirmed | `risk_marker` | "estimating presence and quantity of coronary artery calcium" |
| `K260166` | Bunkerhill Contrast CAC (2026) | confirmed | `risk_marker` | "estimating quantity of coronary artery calcification" |
| `K192763` | syngo.CT CaScoring (2019) | confirmed | `risk_marker` | "calculates the Agatston equivalent score, the mass score and the volume score of each coronary artery" |
| `K201034` | syngo.CT CaScoring (2020) | confirmed | `risk_marker` | "calculates the Agatston equivalent score, the mass score and the volume score of each coronary artery" |
| `K221219` | syngo.CT CaScoring (2022) | confirmed | `risk_marker` | "calculates the Agatston equivalent score, the mass score and the volume score of each coronary artery" |
| `K183268` | AI-Rad Companion (Cardiovascular) (2019) | confirmed | `risk_marker` | "Quantification of the total calcium volume in the coronary arteries" |
| `K222360` | AI-Rad Companion (Cardiovascular) (2023) | confirmed | `risk_marker` | "Quantification of the total calcium volume in the coronary arteries" |
| `K200714` | AVIEW (2020) | confirmed | `risk_marker` | "extracts calcium on coronary artery to provide Agatston score, volume score and mass score" |
| `K214036` | AVIEW (2022) | confirmed | `risk_marker` | "provides the Agatston score, volume score, and mass score … segmenting four main arteries (right coronary artery, left main coronary" |
| `K243689` | AVIEW (2025) | confirmed | `risk_marker` | "provides the Agatston score, volume score, and mass score … segmenting four main arteries (right coronary artery, left main coronary" |
| `K242188` | ClearRead CT CAC | confirmed | `risk_marker` | "calculates the Agatston score as the sum for each artery while also providing the total across all coronary arteries" |
| `K252029` | AI-CVD | confirmed | `risk_marker` | "quantitative imaging measurement modules include coronary artery calcium (CAC) score" |
| `K252217` | CT VScore+ | confirmed | `risk_marker` | "automatically generates calcium scores for the coronary arteries" |
| `K260879` | 4DM | confirmed | `risk_marker` | "Quantify the presence of calcium in the coronary vessels" |
| `K213998` | cvi42 Auto | **negative** | – | "perform calcium scoring" (never says the calcium is coronary) |
| `K223311` | Philips CT 3500 | **negative** | – | "cardiac (Cardiac Calcium Scoring)" (never says the calcium is coronary) |
| `K250330` | 3mensio Workstation | **negative** | – | "quantifying calcifications (calcium scoring)" (never says the calcium is coronary) |
| `K254189` | Synapse 3D Base Tools (V7.2) | **negative** | – | "functional characteristics viewing, and calcium scoring" (never says the calcium is coronary) |

## Close calls, for a human reviewer

- **The four negatives: would you rather count them?** `K213998`, `K223311`, `K250330`, `K254189`.
  Each offers calcium scoring, and each Summary ties it to the coronary arteries (p5, p22, p6, p12).
  Their statements do not, and ADR 0027 rule 2 judges by the statement. This is the same call as
  uOmnispace.CT (`K233209`).
- **`K200714`, `K214036`, `K243689` AVIEW: marker or prediction?** They provide "CAC risk based on age
  and gender". No event is named, so `risk_marker`, like AVIEW CAC.
- **`K242188` ClearRead CT CAC: marker or prediction?** It also derives "the arterial age". That
  restates the score; it is not the likelihood of an event.
- **`K260879` 4DM: is it a measure?** "Quantify the presence of calcium" is read as measuring it.
  It is one function of a nuclear cardiology suite.
- **`K252029` AI-CVD: marker or nothing?** Coronary calcium is one of eleven modules, and the
  statement says the device gives no "risk prediction". A `risk_marker` needs no such claim.

## Versions of the same product

| Product | Submissions here | Already in the seed | Decided alike? |
|---|---|---|---|
| cvi42 | `K213998` (Auto): negative | `K242781`, `K251027`: `risk_marker` | **No.** `K213998` says only "perform calcium scoring". `K242781` says "calcified plaques in the coronary arteries (calcium scoring)". The statements differ, so the decisions do (ADR 0027). |
| AVIEW | `K200714`, `K214036`, `K243689` | `K233211`, `K243696` (AVIEW CAC): `risk_marker` | Yes. |
| syngo.CT CaScoring | `K192763`, `K201034`, `K221219` | – | Yes. Same claim. |
| AI-Rad Companion (Cardiovascular) | `K183268`, `K222360` | – | Yes. Same claim. |
| Bunkerhill CAC | `K230223`, `K240369`, `K260166` | – | Yes. Same measure on different kinds of CT scan. |

The other seven devices are single submissions here.

## What the checks showed

- **19 / 19 excerpts are verbatim** in the stored statement, by the script in
  [finding 0030](0030-plaque-and-calcium-candidates-curated.md) with these 19 submissions as `ids`.
  The source URLs match too.
- **Rehearsal on a copy:** `build-mart` writes 50 rows: 39 `risk_marker`, 10 `event_prediction`, 1
  `acute_event_detection`. `keyword_disagrees` is 0 / 50. None of the 15 adds a sensitivity or
  specificity. The live lakehouse's files were identical before and after.
- **`curation-candidates` lists 8:** the 3 above, Xeleris V (`K201103`) and four Tissue of Origin
  tests.
- **`registry inspect` now counts the mart by relevance type.**

## Still open

- ~~Rebuild the live mart~~ — done 2026-12-31: 50 rows (39 / 10 / 1).
- ~~Read `K201710` and `K230112`~~ — done in
  [finding 0032](0032-calcium-wordings-and-two-cac-leads.md). Still to do: dismiss `K191585`.
- `K230112`'s stored statement is wrong. The reader took a comparison table, not page 3.
