# Changelog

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
