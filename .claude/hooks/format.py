"""Claude Code PostToolUse hook: format and lint the Python file that was just written.

Reads the hook payload on stdin. Exits 0 when there is nothing to say, and 2 with the
remaining problems on stderr, which Claude Code hands back to the assistant.
"""

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _target(payload: bytes) -> Path | None:
    """Return the Python file of this project named by the payload, if any."""
    try:
        file_path = json.loads(payload.decode("utf-8"))["tool_input"]["file_path"]
        path = Path(file_path).resolve()
    except (ValueError, KeyError, TypeError):
        return None
    if path.suffix != ".py" or not path.is_file() or not path.is_relative_to(ROOT):
        return None
    return path


def _python() -> str:
    """Prefer the project's virtual environment, where ruff is installed."""
    for candidate in (ROOT / ".venv/Scripts/python.exe", ROOT / ".venv/bin/python"):
        if candidate.is_file():
            return str(candidate)
    return sys.executable


def _ruff(*args: str) -> subprocess.CompletedProcess[bytes]:
    """Run ruff from the project root so that the project's settings apply."""
    return subprocess.run([_python(), "-m", "ruff", *args], cwd=ROOT, capture_output=True)


def main() -> int:
    """Fix and format the written file, then report what is left."""
    target = _target(sys.stdin.buffer.read())
    if target is None:
        return 0
    # F401 (unused import) is ignored here: an import is often added one edit before its use,
    # and fixing it would delete it. CI still reports it.
    check = _ruff("check", "--fix", "--ignore", "F401", "--force-exclude", str(target))
    formatting = _ruff("format", "--force-exclude", str(target))
    failed = [result for result in (check, formatting) if result.returncode != 0]
    if not failed:
        return 0
    for result in failed:
        sys.stderr.buffer.write(result.stdout + result.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
