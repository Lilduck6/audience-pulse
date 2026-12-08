# Changelog

## 0.2.0 - 2026-12-08

Audience alerts.

- Rules per organisation: a channel and a drop threshold, managed by an administrator.
- A command adds new days, optionally with a simulated incident, and raises alerts.
- Alerts and the history of rule changes in MongoDB, one database and account per organisation.
- Alerts page in French and English, with a link to the day in the overview.
- The overview keeps working when MongoDB is down.
- Browser journeys for the alerts, and backup and update instructions.
- Fixed: with a badly written database address, the `load` and `advance` commands no longer
  print the password in their error message. The migration and the API still pass the
  driver's message to their logs.
- Fixed: no password is written in the CI files any more.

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
