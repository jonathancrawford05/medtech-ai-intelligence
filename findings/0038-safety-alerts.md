# 0038 — Safety alerts, rehearsed on a copy

**Checked 2027-01-02** in a Claude Code session on the maintainer's Mac, on a **copy** of the
lakehouse. Design: [ADR 0032](../docs/adr/0032-safety-alerts.md). Not yet run on the live one.

## What the first run records

| Device | Baseline reports |
|---|---|
| `K213857` HeartFlow Analysis | 37 |
| `K250902` HeartFlow Analysis | 23 |
| `K183646` Acumen Hypotension Prediction Index | 12 |
| `K202280` Cleerly Labs v2.0 | 2 |

- **74 baseline rows and no alerts.** 74 matches the accepted reports counted after PR #40. No confirmed
  device has a linked recall.
- No alert is expected: bronze holds two pulls, made two minutes apart on 2026-12-31.
- The three rejected Arthrex reports on `K183268` are not recorded.
- A second run recorded nothing.
- `inspect` exits 0 and differs only by the new section. The 95 leads are identical.

## Not yet seen on real data

No pull has yet brought a new report, so the `new`, `link_accepted` and `recall_class_changed` rows are
tested only on captured openFDA records, in `tests/test_safety_alerts.py`.

## How to re-check

```bash
uv run pytest -q tests/test_safety_alerts.py
uv run registry safety-alerts     # a second run records 0
uv run registry inspect           # SAFETY ALERTS section
```
