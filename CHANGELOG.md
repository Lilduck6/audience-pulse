# Changelog

## 0.2.0 - 2026-12-08

Audience alerts.

- Rules per organisation: a channel and a drop threshold, managed by an administrator.
- A command adds new days, optionally with a simulated incident, and raises alerts.
- Alerts and the history of rule changes in MongoDB, one database and account per organisation.
- Alerts page in French and English, with a link to the day in the overview.
- The overview keeps working when MongoDB is down.
- Browser journeys for the alerts, and backup and update instructions.
- Fixed: with a badly written database address, the `load` and `advance` commands, the
  migration and the API no longer write the password in their messages or logs.
- Fixed: no password is written in the CI files any more.
- Fixed: a tab whose account changed in another tab switches to the new account at its next
  reading, instead of showing its figures under the previous name.
- Fixed: many requests of one organisation while MongoDB is down no longer delay the others.
- Fixed: `--incident` takes a percentage written in plain digits only.
- A refused request because the alerts are busy is no longer described as an outage.
- The header takes less room on a phone, and the alerts page says that its figures are
  invented.

Updating from 0.1.0 keeps the data: see [docs/operations.md](docs/operations.md).

## 0.1.0 - 2026-12-07

First version.

- Fictional TV and replay data for two organisations, loaded into PostgreSQL.
- Isolation between organisations, enforced in the queries and by row-level security.
- Sign-in with server-side sessions.
- Overview in French and English: indicators, daily curve, channel ranking, tables, filters
  kept in the address.
- Local demonstration with Docker Compose, with backup and restore instructions.
- Tests for the data, the API, the web app and browser journeys; GitLab CI, mirrored on GitHub.
- Claude Code tooling: instructions, a skill, a review agent and a formatting hook.
