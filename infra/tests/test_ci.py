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


@pytest.mark.parametrize("pipeline", PIPELINES)
def test_pipeline_scans_tracked_files_for_secrets(pipeline: str) -> None:
    """A pipeline without the scan would let a secret through when the local hook is absent."""
    assert SCAN in (ROOT / pipeline).read_text(encoding="utf-8")
