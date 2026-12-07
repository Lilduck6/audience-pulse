# Audience Pulse

Demonstration dashboard on **fictional** TV and replay audience data.

## Commands

```bash
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements.lock
.venv/Scripts/python -m pip install --no-deps -e .
git config core.hooksPath .githooks   # once per clone: blocks commits containing secrets
.venv/Scripts/python -m pytest
.venv/Scripts/ruff check .
.venv/Scripts/ruff format .
.venv/Scripts/mypy data api
```

On Linux or macOS, replace `.venv/Scripts` with `.venv/bin`.

## Conventions

- English for code, comments, commits, pull requests and documentation.
- One-line comment or docstring stating the responsibility of each class, function and method.
- Tests first: watch the test fail, then write the code.
- Gitflow: `main`, `develop`, `feature/PULSE-<n>-<slug>`, `release/<version>`.
- Conventional commits ending with the ticket key: `feat(api): ... (PULSE-3)`.
- No secrets in the repository. Local-only default values are labelled as such. A false positive is marked on its line with `# pragma: allowlist secret`, never by skipping the hook.
- All channels, programmes and figures are invented. Never use a real broadcaster's name or brand.

## Reviewing generated code

Code written with an AI assistant is reviewed like any other code, by a human who owns it:

- Can I explain every line to someone else?
- Does a test fail if this behaviour breaks?
- Are external inputs validated, and are queries parameterised?
- Does it add a dependency, a permission or a network call that I did not ask for?
- Is every performance or coverage claim measured?
