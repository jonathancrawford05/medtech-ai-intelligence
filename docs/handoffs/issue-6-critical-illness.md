# Handoff — Issue 6: devices that change critical illness diagnosis

**For:** a developer, or a fresh Claude Code session, on a machine with JDK 17 and Python 3.11.
**Status:** approved by the maintainer, 2027-01-02. Steps 1 and 2 may start. Step 3 waits for the maintainer.

**Goal:** a second curated list beside the mortality mart. It names the FDA-authorised AI devices that could
change **whether, when or at what stage** a critical illness (CI) condition is diagnosed, so that a life insurer
can watch them.

## 1. Why this needs its own list

The mortality mart asks "does it measure or predict a risk of death?" A CI policy pays on something else: a
diagnosis that meets the wording of the policy. A mammography tool is not in the mortality mart, but may
bring a cancer claim forward by years.

**The wording decides the effect.** In the MASAI trial of 105,934 women, AI-supported screening found
more of both kinds of breast cancer ([PMID 39904652](https://pubmed.ncbi.nlm.nih.gov/39904652/)):

| Finding | With AI | Without | Ratio (95% CI) | Under the definitions below |
|---|---|---|---|---|
| Invasive cancer | 270 | 217 | 1.24 (1.04 to 1.48) | Covered |
| Cancer in situ | 68 | 45 | 1.51 (1.03 to 2.19) | Excluded |

One device, two opposite answers for a claims team. So each judgement must name the condition **and** the part
of its definition the device touches.

## 2. The definitions to start from

Two published sets, both read for this plan:

- **UK:** [ABI Guide to Minimum Standards for Critical Illness Cover][abi], 16 September 2022, updated April 2023
  ([copy read for this plan][abi-pdf]; that address may not last).
- **Canada:** [CLHIA Critical Illness Benchmark Definitions][clhia], December 2024: 26 conditions, voluntary.

| Condition | What the definition turns on | Excluded, and so worth watching | Device types that touch it |
|---|---|---|---|
| Cancer | Histology, invasion, stage and grade | In situ. Prostate: ABI below both Gleason 7 and cT2b; CLHIA below both T2 and Gleason 7. Thyroid below T2 | Mammography, lung nodule, prostate MRI, colonoscopy, skin, digital pathology |
| Heart attack | Symptoms, a biomarker rise, and new ECG or imaging changes. ABI sets troponin levels (T over 200 ng/L, I over 500 ng/L) | Angina; myocardial injury without infarction | ECG analysis |
| Stroke | Brain tissue death with a lasting deficit. CLHIA: over 30 days, confirmed by imaging | TIA | CT and MRI triage, perfusion |
| Coronary bypass | Having the surgery. ABI: through the breastbone | Angioplasty, under CLHIA's bypass definition; it has a separate one | FFR-CT, plaque analysis |
| Heart valve | Having the surgery. ABI: through the breastbone | Catheter procedures (CLHIA) | Echo and ECG valve detection, catheter-valve planning |
| Aorta | Having open graft surgery | Stents, endovascular and catheter repair | Aneurysm detection and planning |
| Kidney failure | Permanent dialysis; CLHIA also counts a transplant | Earlier disease | Kidney measurement, urine tests |
| Dementia | Specialist diagnosis and lasting decline | ABI: mild cognitive impairment | Brain MRI and PET analysis |
| Blindness | Permanent loss: 3/60 (ABI), 20/200 (CLHIA) | Earlier disease | Diabetic eye screening |

Store a short paraphrase, the document's version and the page, never the full wording: both are other
organisations' texts. Individual insurers' policies differ, and may be wider.

**Start with cancer, heart attack and stroke.** The ABI guide says they made up over 80% of UK CI claims in 2016.

## 3. How a device can matter

Each judgement has one `ci_mechanism`. A device that matters in two ways for one condition gets two
judgements: in the MASAI example, `finds_disease` for invasive cancer and `finds_precursor` for cancer in situ.

| Value | Meaning | Example to test it on |
|---|---|---|
| `finds_disease` | Finds the condition in people not known to have it | Mammography, lung nodule detection |
| `supplies_evidence` | Gives evidence the definition asks for | Stroke imaging, ECG changes of infarction |
| `sets_severity` | Affects the stage or grade that decides cover | Prostate pathology grading |
| `steers_treatment` | Affects whether a covered operation happens | FFR-CT, catheter-valve planning |
| `finds_precursor` | Finds an earlier stage that is not covered, and may prevent a claim | Colon polyp detection |

And one `used_in`: `screening`, `symptomatic`, `diagnosed` or `inpatient`. Screening and incidental findings
matter most, because the person may be insured and well.

**Do not store a predicted effect on claims.** More, fewer or earlier claims is an actuarial judgement that no
FDA document supports. Record the mechanism, and let the reader judge.

## 4. How many devices

A rough keyword search of the stored intended-use statements, run on the live tables on 2027-01-02 without changing
them. The terms are in [finding 0039](../../findings/0039-critical-illness-candidates.md). 1,604 of 1,709 devices have a statement. **These are candidates, not relevant devices**, and the
groups overlap.

| Condition terms | Devices mentioning them | Of these, decided in 2024 to 2026 |
|---|---|---|
| Cancer, tumour, nodule, polyp | 200 | 110 |
| Stroke, intracranial bleed, vessel blockage | 73 | 30 |
| Coronary stenosis, plaque, FFR | 44 | 22 |
| Valve or aortic disease | 27 | 20 |
| Kidney | 15 | 7 |
| Dementia, multiple sclerosis, Parkinson's | 15 | 6 |
| Heart attack | 8 | 3 |
| Diabetic eye disease, glaucoma | 7 | 2 |
| **Any of these** | **354** | |

Known faults: "tumour" also matches scanners and radiotherapy planning, and "amyloid" matches cardiac amyloidosis.
Product codes will be cleaner for the first batch:

| Product code | What it covers | Devices | Decided in 2024 to 2026 |
|---|---|---|---|
| `QAS` | Triage of urgent findings, stroke among them | 88 | 37 |
| `QDQ` | Detection and diagnosis of suspected lesions | 40 | 22 |
| `QNP` | Gastrointestinal lesion detection | 23 | 15 |
| `POK` | Characterising lesions | 23 | 15 |
| `OEB` | Lung nodule detection | 10 | 4 |
| `PIB` | Diabetic eye screening | 8 | 2 |
| `SHW` | Breast cancer prognosis from pathology or images | 2 | 2 |
| `QPN` | Digital pathology assistance | 2 | 1 |

## 5. Design

Copy the mortality mart's two stages (ADR 0007, 0014). A keyword pass only finds candidates; a curated
judgement is the only gate.

| Piece | Follows | Note |
|---|---|---|
| `config/critical_illness_definitions.yaml` | `outcome_evidence.yaml` | One entry per condition and source: version, page, what it turns on, exclusions |
| `config/critical_illness_seed.yaml` | `mortality_seed.yaml` | One entry per **device, condition and mechanism**, with a quote from the FDA document |
| `silver_critical_illness_evidence` | `silver_outcome_evidence` | Every judgement, confirmed or not |
| `gold_critical_illness_relevant` | `gold_mortality_relevant` | Confirmed rows only |
| `signal_critical_illness` on the leads | `signal_pccp` (ADR 0020) | Tags a movement, never makes one |

**Keep it out of `silver_evidence`.** That table has one row per device. A multi-condition triage tool needs
several rows here, and would multiply rows in every join that reads it.

Each seed entry holds: `submission_number`, `condition`, `ci_mechanism`, `used_in`, `definition_part`,
`evidence_quote`, `source_url`, `notes`, `relevant`, `review`, `reviewer` and `reviewed_on`. Load it through
`transform/curated_yaml.py`, which rejects unknown fields.

**An agent may draft entries, marked `unreviewed`. Only the maintainer confirms one** (ADR 0031's rule).

## 6. Work, as five pull requests

Each is usable alone. Write the tests first. Rehearse on a copy of the lakehouse.

1. **Definitions and schema.** The definitions file, the seed loader, the Pydantic models and the ADR.
   *Done when* an unknown condition or mechanism, a repeated device, condition and mechanism, or a confirmed
   entry with no reviewer is refused; two mechanisms for one device and condition are both kept; and schema
   parity passes.
2. **Candidates report.** `registry ci-candidates`, like `curation-candidates`: by condition, matched on product code
   first and then on terms, with the sentence that matched. Writes nothing.
   *Done when* it finds every device of a hand-picked list of at least 20, and its false matches are counted
   in a finding.
3. **First curation batch.** Cancer, heart attack and stroke, newest first: about 40 devices, refusals included.
   *Done when* the maintainer has answered each one and the close calls are recorded in a finding.
4. **The mart.** `build-ci-mart`, an `inspect` section and a weekly step after `build-mart`.
   *Done when* an unconfirmed entry never reaches gold, an empty mart still has its columns, and device totals
   count distinct submission numbers, never rows.
5. **Monitoring.** The lead signal, and the safety scope. **Needs the safety alerts merged first** (see below).
   *Done when* existing leads are byte-identical, filling the signal creates no lead, and alerts cover both marts.

**Before step 5:** the `safety-alerts` command and its decision record are on branch `feat/safety-alerts`, not on
`main` as this is written. They record each new recall or report once, for the devices in
`gold_mortality_relevant`. What a device's first check finds is stored as a baseline, not an alert. If that work
is not merged, step 5 has to include it.

Step 5 then widens two things to both marts:

- **`fetch-safety`, for adverse events only.** They are fetched only for the mart's devices, one openFDA search
  each. Recalls already cover every device in `silver_devices`.
- **`safety-alerts`**, which reads the mart for its list of devices.

Recording outcome studies for these devices comes later. `outcome_evidence.yaml` has questions about patient
outcomes. Here the question is diagnostic: does using the tool change how many cases are found, and at what
stage? It needs its own value, and an ADR.

## 7. What this will not see

- **Tests that are not on the FDA's AI list.** Blood tests for cancer or Alzheimer's disease, and new troponin
  tests, may move CI claims more than any imaging tool. Most are not AI devices. Covering them needs a new
  source, so decide that after step 4.
- **Devices without a 510(k) Summary.** 105 of 1,709 have no intended-use statement: all 40 De Novo and
  all 22 PMA devices, and 43 cleared through 510(k). List them in the candidates report rather than dropping them.
- **Devices cleared only outside the US.** The definitions are British and Canadian, but the list is of devices
  cleared in the US. A device on it may not be in use in the UK or Canada.
- **How much a device is used.** Clearance is not adoption.

## 8. Rules that bind this work

- The invariants in `CLAUDE.md`: logical table names, append-only bronze, generated schemas.
- `gold_mortality_relevant` and the recorded `gold_device_leads` rows must not change.
- "Not judged" must never read as "not relevant".
- Review follows `docs/pr-review-routine.md`. Findings and ADRs take the next free number.

## 9. Decisions, made by the maintainer on 2027-01-02

| Question | Decision |
|---|---|
| Which definitions first? | Both UK and Canada. They are public and current, and where they differ is useful |
| Which conditions first? | Cancer, heart attack and stroke. Then coronary, valve and aorta |
| Record an expected effect on claims? | No. Mechanism only |
| Are polyp and other precursor tools in scope? | Yes, as `finds_precursor`, shown apart |
| Look beyond the FDA's AI list? | Decide after step 4 |

All five follow the plan's recommendations.

[abi]: https://www.abi.org.uk/media-hub/news-post/updates-to-the-abis-guide-to-minimum-standards-for-critical-illness-cover
[abi-pdf]: https://keystone-cms-production-amfyhhecavg8gneq.northeurope-01.azurewebsites.net/blob/keystoneproduction/publicFile/2026/02/abi-guide-minimum-standards-critical-illness-cover-april2023-cmm1zwsaa001hg9n41i599m19.pdf
[clhia]: https://www.clhia.ca/Consumers/Consumer-Guides/Critical-Illness-Benchmark-Definitions
