"""The weekly script's step order (finding 0026).

The real script runs against a stub ``uv`` that only records its arguments, so
there is no JVM, no network and no lakehouse here. The order matters because
``monitor`` records each snapshot pair once (ADR 0017): a lead recorded before
its Summary is read never gains the PCCP or intended-use signal.
"""

import os
import shutil
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).parents[1] / "scripts" / "local_weekly_run.sh"

EXPECTED_STEPS = [
    "ingest-fda-list",
    "build-silver",  # enrich-openfda reads its device list from silver
    "enrich-openfda",
    "fetch-summaries",
    "extract-documents",
    "extract-intended-use",
    "enrich-predicates",
    "build-silver",  # joins what the steps above added
    "build-mart",
    "monitor",  # before the safety steps, so an openFDA outage cannot cost a week's leads
    "fetch-safety",  # reads the confirmed devices from the mart
    "build-safety",
    "safety-alerts",  # compares the links just built with what is already recorded
    "inspect",
]

STUB_UV = """#!/usr/bin/env bash
# Called as: uv run registry <command> [flags]
if [ "$3" = "--help" ]; then echo "monitor"; exit 0; fi
echo "$3" >> "$STEPS_FILE"
if [ "$3" = "$FAIL_AT" ]; then exit 1; fi
"""


def _run_script(tmp_path: Path, fail_at: str = "") -> tuple[int, list[str]]:
    """Run a copy of the script (it cds to its own parent) and return its steps."""
    scripts, bin_dir = tmp_path / "scripts", tmp_path / "bin"
    scripts.mkdir()
    bin_dir.mkdir()
    script = Path(shutil.copy(SCRIPT, scripts))
    stub = bin_dir / "uv"
    stub.write_text(STUB_UV)
    stub.chmod(0o755)
    steps_file = tmp_path / "steps.txt"
    env = {
        **os.environ,
        "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}",
        "STEPS_FILE": str(steps_file),
        "FAIL_AT": fail_at,
    }
    result = subprocess.run(["bash", str(script)], env=env, capture_output=True, timeout=30)
    return result.returncode, steps_file.read_text().splitlines()


def test_steps_run_in_the_order_the_leads_depend_on(tmp_path):
    returncode, steps = _run_script(tmp_path)
    assert steps == EXPECTED_STEPS
    assert returncode == 0


@pytest.mark.parametrize("failing", ["fetch-summaries", "enrich-predicates"])
def test_a_failed_step_stops_the_run_before_monitor(tmp_path, failing):
    returncode, steps = _run_script(tmp_path, fail_at=failing)
    assert steps == EXPECTED_STEPS[: EXPECTED_STEPS.index(failing) + 1]
    assert returncode == 1


def test_a_failed_safety_pull_comes_after_the_leads_and_is_not_built_from(tmp_path):
    returncode, steps = _run_script(tmp_path, fail_at="fetch-safety")
    assert steps[-2:] == ["monitor", "fetch-safety"]
    assert returncode == 1
