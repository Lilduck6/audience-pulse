# Defects found in generated code

Only defects that really happened are recorded here.

| Date | Defect | How it was found | Fix |
|---|---|---|---|
| 2026-12-07 | The first version of the format hook ran `ruff check --fix` with unused imports fixable, so an import added one edit before its use would have been deleted | A test written before the hook, expecting this risk, failed on the first version | Ignore `F401` in the hook; CI still reports it |
| 2026-12-07 | The hook command assumed the project directory always holds the script. In a session moved to the project after it started, every file write reported a Python error | The hook ran while it was being written, and showed the error | Run the script only if it exists (test added first); CI remains the safety net |
