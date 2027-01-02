#!/usr/bin/env bash
# Weekly local run:
#   ingest -> silver -> enrich -> documents -> silver -> mart -> monitor -> safety -> alerts -> inspect.
# Silver is built twice on purpose: `enrich-openfda` reads its device list from silver,
# so new devices must land there first; the second build joins what was enriched.
# The document steps must finish before `monitor`: it records each snapshot pair only
# once (ADR 0017), so a lead recorded before its Summary is read never gains the
# PCCP or intended-use signal.
# The safety steps (ADR 0028) read the confirmed devices from the mart. They come after
# `monitor` so that an openFDA outage cannot cost a week's leads.
# See docs/runbook-local-monitoring.md for what each step should print.
# Stops at the first failing step; a monitor history barrier exits 1 on purpose.
set -euo pipefail

cd "$(dirname "$0")/.."
mkdir -p logs
log="logs/weekly-$(date +%Y%m%d-%H%M%S).log"

run() {
  echo "==> $*" | tee -a "$log"
  "$@" 2>&1 | tee -a "$log"
}

run uv run registry ingest-fda-list -v
run uv run registry build-silver -v
run uv run registry enrich-openfda -v
run uv run registry fetch-summaries -v
run uv run registry extract-documents -v
run uv run registry extract-intended-use -v
run uv run registry enrich-predicates -v
run uv run registry build-silver -v
run uv run registry build-mart -v
# `monitor` arrives with Issue 3 PR B (#14); skip it cleanly on an older checkout.
if uv run registry --help 2>/dev/null | grep -qw monitor; then
  run uv run registry monitor -v
else
  echo "==> skipping monitor: not in this checkout yet (Issue 3 PR B, #14)" | tee -a "$log"
fi
run uv run registry fetch-safety -v
run uv run registry build-safety -v
run uv run registry safety-alerts -v
run uv run registry inspect

echo "Done. Log: $log"
