# 0036 — Deciding the 120 PMA links

**Checked 2027-01-01** in a cloud session, against FDA's public data (openFDA and FDA's recall
pages). The maintainer decided all 120 the same day. **Run on the live lakehouse
2027-01-01**, after PR #39 merged: see below. Design:
[ADR 0030](../docs/adr/0030-decisions-on-links-waiting-for-review.md). Follows
[finding 0035](0035-recording-link-decisions.md).

## The decisions: 25 accepted, 95 rejected

| Device | Records | Decision | Why |
|---|---|---|---|
| `P980016/S939` Cobalt MRI ICD | 23 | accept | Name a Cobalt, Cobalt XT or Crome ICD, the products S939 covers |
| `P980016/S939` | 87 | reject | Name another Medtronic family: GEM, Marquis, Maximo, Secura, Virtuoso, EnTrust, Evera, Visia AF, Primo, Mirro or EV ICD |
| `P980016/S939` | 2 | reject | Gold-coated Cobalt XT DR, `DDPA2D1G` and `DDPA2D4G`: not among the models S939 lists |
| `P980016/S939` | 1 | reject | Cobalt XT HF Quad, a CRT-D (code `NIK`), not an ICD (`LWS`) |
| `P980016/S939` | 2 | reject | SmartSync clinic programmer software (code `KRG`); one of its 11 apps serves Cobalt and Crome |
| `P220012/S059` Aurora EV ICD | 1 | accept | Same model, `DVEA3E4` |
| `P130020/S005` Senographe Pristina 3D | 1 | accept | Same product name; began after S005 |
| `P140011/S008` MAMMOMAT B.brilliant | 1 | reject | About the Mammomat Inspiration, 2016 |
| `P000041` RapidScreen RS-2000 | 2 | reject | About the later RS-2000D (S1) and RS-Digital (S2) |

The record numbers, reasons and sources are in `config/safety_link_decisions.yaml`. The gold-coated,
CRT-D and software recalls were the close calls.

## S939 is an AI step in the factory

- FDA's PMA record describes `P980016/S939` as a 30-day notice, approved 2025-10-28, that replaces a
  visual inspection with an AI one, with operator review. The AI is not in the defibrillator.
  `P220012/S059` is the same kind of notice, approved the same day.
- **All 115 `P980016` recalls began before S939**, the latest on 2025-06-17. The 23 accepted ones are
  about the same products, not about the AI step. They stay marked `predates_clearance`.
- The 23 come from 5 recall actions. 15 are Class I and 8 are Class II.
- They all list `P980016/S713`, FDA's 2020 approval of Cobalt and Crome. 25 recalls list it: these 23
  and the two gold-coated models.

## Verified

- openFDA holds exactly 115 recalls listing `P980016`, and exactly 5 listing the other four PMAs. Both
  counts match finding 0035.
- 96 records were read for their product and number.

- **The live `build-safety` run of 2027-01-01 applied all 120.** No decision matched no link, and no link
  waits. 120 devices now have a recall (from 117), with 348 recalls (from 323) and 174 actions (from 167).
  `P140011/S008` and `P000041` read `rejected_only`. The 74 accepted reports and the 95 leads are unchanged.

## Assumed

- **24 rejected `P980016` recalls of 2023 were checked by product family only**, through openFDA's
  search, not by exact model. Their entry says so.
- **S939 covers the Crome ICDs by name.** openFDA cuts the trade name off after "Crome MRI I", so its
  Crome models could not be read. Seven accepted recalls rest on this.

## How to re-check

```bash
uv run pytest -q tests/test_safety_decisions.py
uv run registry build-safety      # no "matches no link" warning
uv run registry review-safety     # "No links are waiting for review."
```

To read a recall action at FDA, open its entry's `source`.

## Still open

- A new recall on any of these devices waits for a new decision.
- A decision is not re-checked if openFDA later edits the recall it is about.
