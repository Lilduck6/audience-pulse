"""The versioned pre-commit hook must keep secrets out of Git history."""

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCANNER_DIR = str(Path(sys.executable).parent)


def _fake_key() -> str:
    """Build a fake AWS key at run time, so this file does not trip the scanner itself."""
    return "AKIA" + "Q" * 16


def _environment(path: str) -> dict[str, str]:
    """Isolate Git from the machine's own configuration and set the search path."""
    return {
        **os.environ,
        "PATH": path,
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_AUTHOR_NAME": "Test",
        "GIT_AUTHOR_EMAIL": "test@example.invalid",
        "GIT_COMMITTER_NAME": "Test",
        "GIT_COMMITTER_EMAIL": "test@example.invalid",
    }


def _git(repo: Path, *args: str, path: str | None = None) -> subprocess.CompletedProcess[str]:
    """Run Git in the temporary repository, with the scanner reachable by default."""
    search = path if path is not None else SCANNER_DIR + os.pathsep + os.environ["PATH"]
    return subprocess.run(
        ["git", *args], cwd=repo, env=_environment(search), capture_output=True, text=True
    )


def _has_commit(repo: Path) -> bool:
    """Tell whether anything was committed."""
    return _git(repo, "rev-parse", "--verify", "HEAD").returncode == 0


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    """A fresh repository using the project's hook and baseline."""
    assert _git(tmp_path, "init", "--quiet").returncode == 0
    (tmp_path / ".githooks").mkdir()
    hook = tmp_path / ".githooks" / "pre-commit"
    shutil.copy(ROOT / ".githooks" / "pre-commit", hook)
    hook.chmod(0o755)
    shutil.copy(ROOT / ".secrets.baseline", tmp_path / ".secrets.baseline")
    assert _git(tmp_path, "config", "core.hooksPath", ".githooks").returncode == 0
    return tmp_path


def test_clean_commit_passes(repo: Path) -> None:
    (repo / "app.py").write_text("GREETING = 'hello'\n", encoding="utf-8")
    _git(repo, "add", "app.py")

    result = _git(repo, "commit", "-m", "clean")

    assert result.returncode == 0, result.stdout + result.stderr
    assert _has_commit(repo)


def test_commit_with_fake_aws_key_is_refused(repo: Path) -> None:
    (repo / "settings.py").write_text(f"KEY = '{_fake_key()}'\n", encoding="utf-8")
    _git(repo, "add", "settings.py")

    result = _git(repo, "commit", "-m", "leak")

    assert result.returncode != 0
    assert "AWS" in result.stdout + result.stderr
    assert not _has_commit(repo)


def test_staged_secret_is_refused_even_if_removed_from_the_working_tree(repo: Path) -> None:
    settings = repo / "settings.py"
    settings.write_text(f"KEY = '{_fake_key()}'\n", encoding="utf-8")
    _git(repo, "add", "settings.py")
    settings.write_text("KEY = ''\n", encoding="utf-8")

    result = _git(repo, "commit", "-m", "leak")

    assert result.returncode != 0
    assert not _has_commit(repo)


def test_commit_is_refused_when_the_scanner_is_missing(repo: Path) -> None:
    without_scanner = os.pathsep.join(
        entry
        for entry in os.environ["PATH"].split(os.pathsep)
        if entry and shutil.which("detect-secrets-hook", path=entry) is None
    )
    (repo / "app.py").write_text("GREETING = 'hello'\n", encoding="utf-8")
    _git(repo, "add", "app.py")

    result = _git(repo, "commit", "-m", "unchecked", path=without_scanner)

    assert result.returncode != 0
    assert "detect-secrets" in result.stdout + result.stderr
    assert not _has_commit(repo)
