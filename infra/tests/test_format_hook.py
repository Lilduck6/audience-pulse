"""The Claude Code hook that formats and lints a Python file right after it is written."""

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

HOOK = Path(__file__).resolve().parents[2] / ".claude" / "hooks" / "format.py"


@pytest.fixture
def project(tmp_path: Path) -> Path:
    """A throwaway project holding a copy of the hook."""
    root = tmp_path / "project"
    (root / ".claude" / "hooks").mkdir(parents=True)
    shutil.copy(HOOK, root / ".claude" / "hooks" / "format.py")
    return root


def _run(project: Path, payload: str) -> subprocess.CompletedProcess[bytes]:
    """Send a hook payload on stdin, as Claude Code does."""
    return subprocess.run(
        [sys.executable, str(project / ".claude" / "hooks" / "format.py")],
        input=payload.encode("utf-8"),
        capture_output=True,
        cwd=project,
    )


def _written(path: Path) -> str:
    """The payload Claude Code sends after writing a file."""
    return json.dumps({"tool_input": {"file_path": str(path)}}, ensure_ascii=False)


def test_reformats_a_badly_formatted_python_file(project: Path) -> None:
    target = project / "app.py"
    target.write_text("x=1\n", encoding="utf-8")

    result = _run(project, _written(target))

    assert result.returncode == 0, result.stderr
    assert target.read_text(encoding="utf-8") == "x = 1\n"


def test_handles_a_non_ascii_file_name(project: Path) -> None:
    target = project / "été.py"
    target.write_text("x=1\n", encoding="utf-8")

    result = _run(project, _written(target))

    assert result.returncode == 0, result.stderr
    assert target.read_text(encoding="utf-8") == "x = 1\n"


def test_keeps_an_import_that_is_not_used_yet(project: Path) -> None:
    target = project / "app.py"
    target.write_text("import os\n", encoding="utf-8")

    result = _run(project, _written(target))

    assert result.returncode == 0, result.stderr
    assert target.read_text(encoding="utf-8") == "import os\n"


def test_ignores_non_python_files(project: Path) -> None:
    target = project / "notes.md"
    target.write_text("x=1\n", encoding="utf-8")

    result = _run(project, _written(target))

    assert result.returncode == 0, result.stderr
    assert target.read_text(encoding="utf-8") == "x=1\n"


def test_reports_remaining_lint_errors_with_exit_code_2(project: Path) -> None:
    target = project / "app.py"
    target.write_text("print(undefined_name)\n", encoding="utf-8")

    result = _run(project, _written(target))

    assert result.returncode == 2
    assert b"F821" in result.stderr


@pytest.mark.parametrize(
    "payload",
    ["", "not json", "[]", "{}", '{"tool_input": {}}', '{"tool_input": {"file_path": 3}}'],
)
def test_exits_0_on_invalid_or_empty_stdin(project: Path, payload: str) -> None:
    result = _run(project, payload)

    assert result.returncode == 0, result.stderr
    assert result.stderr == b""


def test_ignores_a_path_outside_the_project(project: Path) -> None:
    outside = project.parent / "elsewhere.py"
    outside.write_text("x=1\n", encoding="utf-8")

    result = _run(project, _written(outside))

    assert result.returncode == 0, result.stderr
    assert outside.read_text(encoding="utf-8") == "x=1\n"
