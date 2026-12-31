# 0033 — Recalls and adverse events, first pull

**Verified 2026-12-31** in a Claude Code session on the maintainer's Mac, against live openFDA, on a
**copy** of the lakehouse. **The live lakehouse does not have these tables yet.** Design:
[ADR 0028](../docs/adr/0028-recalls-and-adverse-events.md).

## Result

| | Checked | Linked | Needs review only | None found |
|---|---|---|---|---|
| Recalls | 1,709 devices | 116 | 6 | 1,587 |
| Adverse events | 52 confirmed devices | 4 | 1 | 47 |

- **Recalls:** 322 distinct items from 166 actions. By class: 8 Class I, 296 Class II, 6 Class III, 12
  with no enforcement record.
- **Reports:** 74 accepted: 66 malfunctions, 8 injuries, no deaths. They cover `K213857` (37),
  `K250902` (23), `K183646` (12) and `K202280` (2).
- **None of the 52 confirmed devices has a recall linked or waiting for review.** That says nothing
  about whether they are safe.

## Against the spike

| Case | Spike | Here |
|---|---|---|
| `K213857` HeartFlow | 37, accept | 37 accepted (maker, brand, product code) |
| `K183268` AI-Rad Companion | 3, review | 3 for review; nothing agrees |
| `K183133` MRCP+ | 2, review | 2 for review; nothing agrees |
| `K213642` Voluson | accept | 202 accepted, on maker only |
| Recalls | 117 devices, 323 items, 167 events | 116 / 322 / 166 accepted, plus 1 for review |
| Confirmed devices with a recall | 0 of 50 | 0 of 52 |

`K183133` and `K213642` are not confirmed devices, so the pipeline does not fetch their events. They
are tested on captured records.

**The recall difference is explained in full.**

- The spike matched numbers exactly as written. Doing the same here gives 117 / 323 / 167.
- One of those fails the link rule: `P950009`, whose recall is from "Becton Dickinson & Co." while the
  list says "BD DIAGNOSTICS". Its brand and product code differ too.
- Reading every PMA spelling and matching on the base number adds 5 devices and 120 items. All 120
  are `pma_base`, so none is accepted. 115 of them belong to `P980016/S939`.

## What the data does

- **PMA numbers in recalls** are spelled at least a dozen ways: `P980016S713` (the most common for a
  supplement), `P980016/S37`, `P010032-S023`, `P050052/SO52` with a letter O. A few are malformed
  (`P8600004`) and are not guessed at.
- **PMA numbers in event reports** are mostly the bare number, sometimes `P980016/S062` or
  `P980016/S37`. Searching `P980016/S939` finds nothing; `P980016` finds 43,040. So a supplement is
  searched by its base number. No confirmed device is a PMA today.
- **Five accepted recalls began before the clearance they list:** `K203314`, `K212441`, `K213583`,
  `K231190` and `K233562`.
- **openFDA's limits:** above 100 rows a page it answers 403 `API_KEY_MISSING` without a key, and
  `skip` stops at 25,000.
- **A wrong path returns a plain 404 page**, not `NOT_FOUND`. Reading any 404 as "no matches" would
  have turned a broken address into "no reports".

## Links worth a person's look

- **`K170250`** (SmartTarget) is accepted for `Z-1243-2026`, a "Focalyx Fusion" recall by Focalyx
  Technologies, on product code alone. The recall lists the number, but the maker and brand differ.
- The other links accepted on product code alone are `K161959` (ClearView, recalled as Koios) and
  devices from United Imaging ("UIH Technologies") and BK Medical ("B-K Medical"). Those read as the
  same companies under other names, which was judged from the text and not looked up.
- **`P130020/S005`** (Senographe Pristina 3D) is held for review because its recall names the bare
  `P130020`, although the product name is the same.

## Checks

- Rebuilding twice gives the same rows. `inspect` exits 0. `monitor` appended nothing.
- The full pull took 34 seconds and peaked at about 390 MB of memory in the Python process.

## Still open

- After merge, on the Mac: `uv run registry build-mart`, `fetch-safety`, `build-safety`. The live mart
  has not been rebuilt since PR #34 either; without that, events cover 50 devices, not 52.
- There is no way yet to record a person's decision on a `needs_review` link.
- Not covered: brand-name matching, new lead categories, ECRI.

## How to re-check

```bash
uv run pytest -q tests/test_openfda_safety.py          # includes two live, read-only tests
REGISTRY_LAKEHOUSE_ROOT=<a copy> uv run registry fetch-safety
REGISTRY_LAKEHOUSE_ROOT=<a copy> uv run registry build-safety
```
