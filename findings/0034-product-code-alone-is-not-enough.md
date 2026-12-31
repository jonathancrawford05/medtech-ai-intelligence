# 0034 — Links resting on the product code alone, and four company names checked

**Verified 2026-12-31** in a Claude Code session on the maintainer's Mac, on a **copy** of the
lakehouse, over the records already stored. Follows the review of PR #35. Design:
[ADR 0029](../docs/adr/0029-a-product-code-alone-is-not-agreement.md).

## Accepted counts

| Accepted | Before | New rule, old names | New rule, checked names |
|---|---|---|---|
| Device–recall links | 388 | 378 | 388 |
| Devices with a recall | 116 | 114 | 116 |
| Distinct recalls | 322 | 313 | 322 |
| Recall actions | 166 | 163 | 166 |
| Devices needing review only | 6 | 8 | 6 |
| Event reports | 74 | 74 | 74 |

**The totals match, but the links are not the same.** `K170250` / `Z-1243-2026` leaves (Class II) and
`P950009` / `Z-0081-2019` joins (Class III), so Class II goes from 296 to 295 and Class III from 6
to 7. No confirmed device is affected: all 52 still have no recall linked or waiting.

The seven new shared first words change no link today.

## The company names, checked

| Name in the recall | Same company as | Source |
|---|---|---|
| UIH Technologies LLC | United Imaging | [United Imaging's prospectus](https://static.sse.com.cn/stock/disclosure/announcement/c/202204/001116_20220408_AY0O.pdf) (2022), p. 89: its US production base, 100% held indirectly. Its [2025 half-year report](https://global.united-imaging.com/-/media/uih/pdf/investor/20260309-cn/united-imaging-healthcare-first-half-year-report-for-2025.pdf), p. 4, still lists it as a controlled subsidiary. |
| B-K Medical A/S | BK Medical ApS | openFDA: the recall and the `K223830` clearance give the same address (Mileparken 34, Herlev). FDA registration 9680269 lists the owner as GE HealthCare, recorded as `parent`. |
| Becton Dickinson & Co. | BD Diagnostics | openFDA: the FDA registration holding `P950009` is Becton, Dickinson & Co., 7 Loveton Circle, Sparks (1119779). The recall has the same number and "BD Diagnostic" in its address. |
| Koios Medical, Inc. | ClearView Diagnostics | FDA Summary for [`K190442`](https://www.accessdata.fda.gov/cdrh_docs/pdf19/K190442.pdf): "Koios Medical (fka ClearView Diagnostics, Inc.)", about `K161959`. |

- "Becton, Dickinson & Co. (Sparks)" is added as well, since event reports write it that way.
- **TriPath Imaging is not added.** Four captured `P950009` reports name it and one names no maker.
  They stay in review. `P950009` is not a confirmed device, so the pipeline does not fetch them.

## `K170250` looks genuine, but waits for a person

FDA's registration listing has `K170250` under Focalyx Technologies, the firm that recalled it. A
search summary of a [UCL notice](https://www.ucl.ac.uk/enterprise/news/2020/jan/ucl-developed-technology-prostate-cancer-acquired-us-firm)
says SmartTarget Ltd sold its technology in 2020 to Intuitive Fusion, owner of the Focalyx Suite; the
page itself could not be opened. So the recall is very probably about this device. The companies are
still different, so no alias is added. There is no way yet to record a person's decision on a link.

## Old checks in `inspect`

A device that leaves the mart keeps its last event check. `inspect` and `build-safety` now say when
some checks are older than the newest: `52 device(s) checked, last on 2026-12-31 · 1 older, back to
2026-01-05`. The counts still include those devices.

## Checks

- Compared link by link before and after: only `K170250` and `P950009` change status.
- `build-silver` then `monitor` on the copy appended nothing, and the 95 leads are identical.
- `inspect` exits 0.

## Still open

- After merge, on the Mac: `uv run registry build-silver`, then `build-safety`. No download is needed.
- Other unrelated companies share a distinctive first word, such as "Eko Devices" and "Eko.Ai", or
  "AIQ Global" and "AIQ Solutions". The maker rule reads each pair as one company. No
  accepted link is wrong for this reason today: every link resting on the maker without the brand was
  read, and each names the same company group.
