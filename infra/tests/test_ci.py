"""Both CI providers must repeat the secret scan that the local hook runs."""

from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCAN = "git ls-files -z | xargs -0 detect-secrets-hook --baseline .secrets.baseline"


@pytest.mark.parametrize("pipeline", [".gitlab-ci.yml", ".github/workflows/ci.yml"])
def test_pipeline_scans_tracked_files_for_secrets(pipeline: str) -> None:
    """A pipeline without the scan would let a secret through when the local hook is absent."""
    assert SCAN in (ROOT / pipeline).read_text(encoding="utf-8")
