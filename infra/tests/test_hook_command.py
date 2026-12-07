"""The command in .claude/settings.json, run through a shell as Claude Code runs it."""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _shell() -> str:
    """Find a POSIX shell; on Windows it ships with Git."""
    found = shutil.which("sh")
    if found:
        return found
    git = shutil.which("git")
    assert git, "git is required"
    return str(Path(git).resolve().parents[1] / "bin" / "sh.exe")


def _command() -> str:
    """Read the hook command exactly as configured."""
    settings = json.loads((ROOT / ".claude" / "settings.json").read_text(encoding="utf-8"))
    return str(settings["hooks"]["PostToolUse"][0]["hooks"][0]["command"])


def _run(project_dir: Path, payload: str) -> subprocess.CompletedProcess[bytes]:
    """Run the configured command with the given project directory."""
    env = {
        **os.environ,
        "CLAUDE_PROJECT_DIR": str(project_dir),
        "PATH": str(Path(sys.executable).parent) + os.pathsep + os.environ["PATH"],
    }
    return subprocess.run(
        [_shell(), "-c", _command()], input=payload.encode("utf-8"), env=env, capture_output=True
    )


def test_stays_silent_when_the_project_directory_has_no_hook(tmp_path: Path) -> None:
    result = _run(tmp_path, "{}")

    assert result.returncode == 0, result.stderr
    assert result.stderr == b""


def test_passes_lint_errors_back_when_the_hook_is_there(tmp_path: Path) -> None:
    (tmp_path / ".claude" / "hooks").mkdir(parents=True)
    shutil.copy(ROOT / ".claude" / "hooks" / "format.py", tmp_path / ".claude" / "hooks")
    target = tmp_path / "app.py"
    target.write_text("print(undefined_name)\n", encoding="utf-8")

    result = _run(tmp_path, json.dumps({"tool_input": {"file_path": str(target)}}))

    assert result.returncode == 2
    assert b"F821" in result.stderr
