"""Both CI providers must repeat the local checks, with the services the tests need."""

from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCAN = "git ls-files -z | xargs -0 detect-secrets-hook --baseline .secrets.baseline"
PIPELINES = [".gitlab-ci.yml", ".github/workflows/ci.yml"]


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
