# Audience Pulse

Demonstration dashboard on **fictional** TV and replay audience data.

## Commands

```bash
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements.lock
.venv/Scripts/python -m pip install --no-deps -e .
git config core.hooksPath .githooks   # once per clone: blocks commits containing secrets
docker compose up -d --wait db mongo   # the tests need PostgreSQL and MongoDB
.venv/Scripts/python -m pytest
.venv/Scripts/ruff check .
.venv/Scripts/ruff format .
.venv/Scripts/mypy data api
```

On Linux or macOS, replace `.venv/Scripts` with `.venv/bin`.

Web app, from `web/` (Node 26):

```bash
npm ci
npm run dev          # http://localhost:5173, proxies /api to the API on port 8000
npm run lint && npm run typecheck && npm test && npm run build
```

TypeScript stays on 6.0 until `typescript-eslint` supports 7.

Use the project's `npm` scripts: `npx` can download a package without asking.

Browser journeys, on the whole stack (copy `.env.example` to `.env` first):

```bash
docker compose up -d --build web          # http://127.0.0.1:8080
docker compose run --rm --build alerts-init    # MongoDB databases and accounts for alerts
docker compose run --rm --build e2e       # read-only journeys
```

The alert journeys write data and are skipped unless `PULSE_E2E_WRITE` is `rules` or `results`.
Play them only on a stack you throw away, in the order of `.gitlab-ci.yml`. Never run them, or
`python -m pulse_data advance`, on an installation whose data is kept.

## Database

Copy the values of `.env.example` into your environment (they are local only), then:

```bash
.venv/Scripts/alembic upgrade head
.venv/Scripts/python -m pulse_data load      # two years of fictional data, and demo accounts
.venv/Scripts/uvicorn --factory pulse_api.main:app_from_env   # API on http://127.0.0.1:8000/api/docs
```

The tests create their own `pulse_test` database. They set the password of the `pulse_app`
role from `PULSE_APP_PASSWORD`, which all databases share. It has no default: set it in your
shell before `pytest` (the local value is in `.env.example`).

Demonstration accounts: `admin@boreal.example`, `analyst@boreal.example`, and the same for
`sextant.example`. With `PULSE_LOCAL_DEMO=true` their password is `PULSE_DEMO_PASSWORD`.
Without it, set one `PULSE_PASSWORD_<ORGANISATION>_<ROLE>` per account, all different. To change
a password, set the new value and run `python -m pulse_data load --if-empty`.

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
