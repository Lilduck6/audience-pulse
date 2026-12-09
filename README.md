# Audience Pulse

A small multi-tenant web application for following TV and replay audiences: two client
organisations share it, and neither can see the other's channels.

**All data is fictional.** Channels, programmes and figures are invented.

![Overview of one organisation: three indicators, the daily curve and the channel ranking](docs/screenshots/overview.jpg)

[Watch the demo](docs/demo/audience-pulse-fr.mp4) (33 seconds, French captions, MP4), and
[the alerts](docs/demo/audience-pulse-alerts-fr.mp4) (45 seconds, with a simulated drop).

## What it does

- Sign in as a user of one organisation, in French or English.
- Three indicators over a chosen period and channel, a daily audience curve and a ranking of
  the organisation's channels. Their exact meaning is in [docs/metrics.md](docs/metrics.md).
- Each chart has a table giving the same values.
- Alerts when a channel's audience drops against its usual level, with rules set by the
  organisation's administrator ([how a drop is measured](docs/metrics.md)).
- The period and channel are in the address, so a link restores the same view.

It runs on one computer. It is not hosted online ([why](docs/adr/0004-hosting.md)).

## Run it

You need Docker with Compose v2. From a fresh clone:

```bash
cp .env.example .env
docker compose up -d --build web
docker compose run --rm --build alerts-init    # audience alerts, kept in MongoDB
```

The first start creates the schema and loads two years of fictional data. Then open
<http://127.0.0.1:8080> and sign in as `analyst@boreal.example` or `analyst@sextant.example`
(also `admin@` for each), with the `PULSE_DEMO_PASSWORD` written in your `.env`. These values
are for your own computer only.

`docker compose down` stops it and keeps the data. Keeping it running, backups and restore are
in [docs/operations.md](docs/operations.md).

### Try an alert

Sign in as `admin@boreal.example` and create a rule on the Alerts page (for example Azur 1,
25 %). Alerts are raised when new days of data are added. This adds one day with a **simulated
incident**, a 40 % drop on that channel:

```bash
docker compose run --rm alerts-init python -m pulse_data advance --to 2026-12-01 --incident azur:2026-12-01:40
```

It adds data for good: back up first anything you want to keep as it is
([docs/operations.md](docs/operations.md)). Without `alerts-init`, the rest of the application
works and the Alerts page says it cannot load.

## How it is built

```
browser ── nginx ── FastAPI ──┬── PostgreSQL   audiences, accounts, alert rules
           React app  /api    │                row-level security
                              └── MongoDB      alerts and history of rule changes
                                               one database and account per organisation
```

| Folder | Content |
|---|---|
| `data/` | Deterministic generator of the fictional data, and its loading |
| `api/` | FastAPI application and database migrations |
| `web/` | React and TypeScript application, and the browser tests |
| `infra/` | Compose overlay and repository checks |
| `docs/` | Decisions (`adr/`), user stories, metrics, operations |

## How organisations are kept apart

- The organisation always comes from the signed-in session, never from a request parameter.
- Every query on an organisation's data filters on it, **and** PostgreSQL row-level security
  enforces it again.
- The API connects with a role that owns nothing and cannot bypass those rules.
- Asking for another organisation's channel answers like asking for one that does not exist.
- In MongoDB, each organisation has its own database and account: the server itself refuses
  crossing over.

Reasons and limits: [ADR 0001](docs/adr/0001-postgres-row-level-security.md),
[ADR 0002](docs/adr/0002-server-side-sessions.md) and
[ADR 0005](docs/adr/0005-mongodb-for-alerts.md).

## Tests

With the application running:

```bash
docker compose run --rm --build e2e    # browser journeys, with automated accessibility checks
```

These journeys only read. The alert journeys write rules and add days, so they are skipped
unless `PULSE_E2E_WRITE` is set: CI plays them in order on a stack that is thrown away (see
`.gitlab-ci.yml`). Do not set it on data you want to keep.

For the Python and web tests, with Python 3.12 and Node 26:

```bash
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements.lock
.venv/Scripts/python -m pip install --no-deps -e .
.venv/Scripts/python -m pytest
cd web && npm ci && npm run lint && npm run typecheck && npm test && npm run build
```

On Linux or macOS, replace `.venv/Scripts` with `.venv/bin`. The Python tests use the two
databases of Compose, on ports 5432 and 27017
(`docker compose up -d --wait db mongo`). Set `PULSE_APP_PASSWORD` in your shell before `pytest`: the
tests set the password of the application's database role and never choose it themselves. Use
the value of your `.env`, copied from `.env.example`. In PowerShell:

```powershell
$env:PULSE_APP_PASSWORD = ((Select-String '^PULSE_APP_PASSWORD=' .env).Line -split '=|\s+#')[1]
```

In a POSIX shell:

```bash
export PULSE_APP_PASSWORD="$(sed -n 's/^PULSE_APP_PASSWORD=\([^ ]*\).*/\1/p' .env)"
```

If you changed the owner's password in `.env`, set the same `DATABASE_URL` too. If port 5432
is taken, set `PULSE_DB_PORT` in `.env` and the same port in `DATABASE_URL`.

## Working with an AI assistant

The code is written with an AI assistant, in small merge requests that a person reads and
merges. The context given to it and the tools made for this project are described in
[docs/ai-workflow.md](docs/ai-workflow.md). Defects found in generated code are listed, with
how each one was found, in [docs/ai-review-log.md](docs/ai-review-log.md).

## Known limits

- No online hosting, so no HTTPS in front of the application.
- Only one copy can run on a computer at a time: the proxy's network address is fixed.
- The other organisation's daily total can be estimated from the market total
  ([ADR 0001](docs/adr/0001-postgres-row-level-security.md)).
- Sign-in attempts are limited per e-mail and address only; there is no password reset and no
  second factor ([ADR 0002](docs/adr/0002-server-side-sessions.md)).
- Accessibility is checked automatically on the sign-in, overview and alerts pages, and the
  keyboard on two journeys. It has not been tried with a screen reader.
- Date fields follow the browser's language, which can differ from the one chosen in the app.
- On the narrowest phones (320 px wide) the header takes four rows.
- If another tab signs in as someone else, this tab keeps showing what it had already read, under
  the previous name, until it reads something again; it then switches to the new account.
- Alerts are raised only when days are added, by a command run by hand: there is no scheduler
  and no e-mail. Rules cannot be edited, only replaced.
- The days that trigger an alert are simulated, like all the data
  ([how a drop is measured, and its limits](docs/metrics.md)).
- No programme drill-down or export.
