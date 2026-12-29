"""The routine test commands must not select the live tests.

Some ``live_network`` tests are recorders: they re-download FDA documents and
rewrite ``tests/fixtures/``. Only ``make test-live`` may select them.
"""

import re
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).parents[1]
LIVE_MARKERS = ("live_network", "live_ollama")


@pytest.mark.parametrize("target", ["test", "test-fast"])
def test_make_targets_deselect_the_live_tests(target):
    recipe = re.search(rf"^{target}:.*\n\t(.+)$", (ROOT / "Makefile").read_text(), re.MULTILINE)
    assert recipe is not None
    for marker in LIVE_MARKERS:
        assert f"not {marker}" in recipe.group(1)


def test_the_compose_test_service_deselects_the_live_tests():
    compose = yaml.safe_load((ROOT / "docker-compose.yml").read_text())
    command = compose["services"]["test"]["command"]
    assert command[0] == "pytest"
    expression = command[command.index("-m") + 1] if "-m" in command else ""
    for marker in LIVE_MARKERS:
        assert f"not {marker}" in expression
