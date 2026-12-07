# Defects found in generated code

Only defects that really happened are recorded here.

| Date | Defect | How it was found | Fix |
|---|---|---|---|
| 2026-12-07 | The first version of the format hook ran `ruff check --fix` with unused imports fixable, so an import added one edit before its use would have been deleted | A test written before the hook, expecting this risk, failed on the first version | Ignore `F401` in the hook; CI still reports it |
| 2026-12-07 | The hook command assumed the project directory always holds the script. In a session moved to the project after it started, every file write reported a Python error | The hook ran while it was being written, and showed the error | Run the script only if it exists (test added first); CI remains the safety net |
| 2026-12-07 | Running the tests against a remote server would have given the application role the local password published in the repository | Isolation review by a second agent | Tests refuse a non-local server, except the CI database with its own password (tests added first) |
| 2026-12-07 | The migration sent the application password in clear text in `ALTER ROLE`, where server logs can keep it | Isolation review by a second agent | Send a SCRAM hash built on the client (test added first) |
| 2026-12-07 | The documentation said the market total never reveals the other organisation. It can be estimated within about a point | Isolation review by a second agent, then measured on the loaded data | Claim corrected and the limit recorded in ADR 0001 |
