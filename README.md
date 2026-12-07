# Audience Pulse

A dashboard for exploring TV and replay audiences, built end to end (data, API, web app).

[Watch the local demo (33 seconds, French captions, MP4)](docs/demo/audience-pulse-fr.mp4) · [Local operation and restore rehearsal](docs/operations.md)

**All data is fictional.** Channels, programmes and figures are invented.

Status: work in progress. Done so far: a deterministic data generator, and its loading into PostgreSQL with row-level security between two fictional organisations. The API handles sign-in with server-side sessions and serves the overview figures of the signed-in organisation. The web app signs users in, in French or English, and shows the three indicators, the daily audience curve and the channel ranking over a chosen period and channel, each chart with a table of the same values. Chromium checks shared links, organisation-specific filters, keyboard navigation and automated accessibility on the login and overview pages.

See [CLAUDE.md](CLAUDE.md) for the setup and test commands.

## Run the local demonstration

Copy `.env.example` to `.env` and run `docker compose up -d --build web`.
Open [Audience Pulse](http://127.0.0.1:8080) and sign in as
`analyst@boreal.example` or `analyst@sextant.example` with the local
`PULSE_DEMO_PASSWORD` in your environment file. First startup creates the
schema and loads two years of fictional data.

Run the four browser journeys with `docker compose run --rm --build e2e`.
Run `docker compose down` to stop the stack and retain the data.
