"""Both CI providers must repeat the local checks, with the services the tests need."""

import re
from collections.abc import Iterator
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
SCAN = "git ls-files -z | xargs -0 detect-secrets-hook --baseline .secrets.baseline"
PIPELINES = [".gitlab-ci.yml", ".github/workflows/ci.yml"]
# A password of a throwaway database: a label and the number of the run, nothing to keep.
_PER_RUN = re.compile(r"ci-(db|app|mongo)-(\$CI_PIPELINE_ID|\$\{\{ github\.run_id \}\})")
_URL_PASSWORD = re.compile(r"://[^/:@\s]+:(?P<password>[^@]+)@")


def _settings(node: object, key: str = "") -> Iterator[tuple[str, str]]:
    """Yield every key and text value of a parsed pipeline."""
    if isinstance(node, dict):
        for name, value in node.items():
            yield from _settings(value, str(name))
    elif isinstance(node, list):
        for item in node:
            yield from _settings(item, key)
    elif isinstance(node, str):
        yield key, node


@pytest.mark.parametrize("pipeline", PIPELINES)
def test_pipeline_writes_no_password(pipeline: str) -> None:
    """A password written here stays in the history of a public repository."""
    parsed = yaml.safe_load((ROOT / pipeline).read_text(encoding="utf-8"))
    written, checked = [], 0
    for key, value in _settings(parsed):
        in_address = _URL_PASSWORD.search(value)
        passwords = [value] if key.endswith("PASSWORD") else []
        passwords += [in_address["password"]] if in_address else []
        checked += len(passwords)
        # Only the key is reported: the value must not reach a log.
        written += [key for password in passwords if not _PER_RUN.fullmatch(password)]
    assert written == []
    # The owner, application and MongoDB passwords, two of them repeated in an address.
    assert checked == 5


@pytest.mark.parametrize("pipeline", PIPELINES)
def test_pipeline_gives_the_tests_a_mongodb_server(pipeline: str) -> None:
    """Without it the isolation of the alert databases would never be checked in CI."""
    text = (ROOT / pipeline).read_text(encoding="utf-8")
    assert "mongo:8" in text
    assert "MONGO_ADMIN_URL" in text


def _browser_commands(pipeline: str) -> list[str]:
    """Return the shell commands of the browser journeys job, in order."""
    parsed = yaml.safe_load((ROOT / pipeline).read_text(encoding="utf-8"))
    if "jobs" in parsed:
        return [step["run"] for step in parsed["jobs"]["e2e"]["steps"] if "run" in step]
    return list(parsed["e2e"]["script"])


@pytest.mark.parametrize("pipeline", PIPELINES)
def test_pipeline_plays_the_alert_journeys_in_order(pipeline: str) -> None:
    """The first run has no MongoDB; each write journey needs what the step before it made."""
    commands = [c for c in _browser_commands(pipeline) if c.startswith("docker compose")]
    assert commands == [
        "docker compose up -d --build web",
        "docker compose run --build --rm e2e",
        "docker compose run --build --rm alerts-init",
        "docker compose run --rm -e PULSE_E2E_WRITE=rules e2e",
        "docker compose run --rm alerts-init python -m pulse_data advance "
        "--to 2026-12-01 --incident azur:2026-12-01:40",
        "docker compose run --rm -e PULSE_E2E_WRITE=results e2e",
    ]


@pytest.mark.parametrize("pipeline", PIPELINES)
def test_pipeline_scans_tracked_files_for_secrets(pipeline: str) -> None:
    """A pipeline without the scan would let a secret through when the local hook is absent."""
    assert SCAN in (ROOT / pipeline).read_text(encoding="utf-8")
