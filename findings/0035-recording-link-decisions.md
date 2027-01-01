# 0035 — Recording decisions on links waiting for review

**Closed:** the five PMA devices still open below were decided in
[finding 0036](0036-deciding-the-pma-links.md).

**Verified 2026-12-31** in a Claude Code session on the maintainer's Mac, on a **copy** of the
lakehouse. Design: [ADR 0030](../docs/adr/0030-decisions-on-links-waiting-for-review.md).

## Waiting today: 124 links on 7 devices

| Device | Waiting | Why |
|---|---|---|
| `K170250` SmartTarget | 1 recall | Recalled by Focalyx; only the product code agrees |
| `K183268` AI-Rad Companion | 3 reports | About an Arthrex implant; nothing agrees |
| `P130020/S005` Senographe Pristina 3D | 1 recall | Names the bare `P130020`; maker, brand and code agree |
| `P220012/S059` Aurora EV ICD | 1 recall | Names the bare `P220012`; maker, brand and code agree |
| `P140011/S008` MAMMOMAT B.brilliant | 1 recall | Names the bare `P140011` and another model, Mammomat Inspiration |
| `P000041` RapidScreen RS-2000 | 2 recalls | Name supplements S1 and S2, other models |
| `P980016/S939` Cobalt MRI ICD | 115 recalls | Name the PMA family or another supplement |

The file first shipped empty, because the decisions are the maintainer's. The first two rows are now
decided: see below.

## Checks, on the copy

- **Empty file:** every link is the same as before.
- **Trial decisions:** accepting `K170250` gives 117 devices, 323 recalls and 167 actions. Rejecting the
  three Arthrex reports makes `K183268` read `rejected_only`; the 74 accepted reports do not change.
- **A mistyped recall number** changes nothing and is listed as a warning.
- **Emptying the file again** restores the first result exactly.
- `monitor` appended nothing, the 95 leads are identical, and `inspect` exits 0.
- `inspect` and `review-safety` also read the live tables, which do not have the new columns yet.

## Review follow-up

- **A slip in the file could undo every decision.** A mistyped, missing or repeated `decisions` key
  loaded as no decisions, with no error. So did an empty file. All now stop the build.
- **Two entries run together lost the first.** Without its leading dash, the second entry's keys replaced the
  first's. A repeated key anywhere in the file now stops the build.
- `review-safety` and the unmatched-decision warning of `build-safety` now have tests.

## First decisions, 2027-01-01

The maintainer decided four links. Each record number matched a stored link that was waiting.

| Device | Records | Decision | Why |
|---|---|---|---|
| `K170250` | `Z-1243-2026` | accept | [FDA's recall page](https://www.accessdata.fda.gov/scripts/cdrh/cfdocs/cfRES/res.cfm?id=217697) lists `K170250` and is headed "Class 2 Device Recall SmartTarget" |
| `K183268` | `11991234`, `14435496`, `15758790` | reject | About Arthrex's TensionLoc implant, cleared as [`K183628`](https://www.accessdata.fda.gov/scripts/cdrh/cfdocs/cfPMN/pmn.cfm?ID=K183628): two digits look swapped |

On a copy, only these four links change. 117 devices have a recall (from 116), with 323 recalls (from
322) and 167 actions (from 166). `K183268` reads `rejected_only`, and the 74 accepted reports stay.
120 links on 5 devices still wait.

## How to record one

1. `uv run registry review-safety` (`--device K183268` lists all of one device).
2. Add an entry to `config/safety_link_decisions.yaml`. The file shows the format.
3. `uv run registry build-safety`, and check that no warning names it.

## Still open

- The five PMA devices above.
- A decision is not re-checked if openFDA later edits the recall it is about.
