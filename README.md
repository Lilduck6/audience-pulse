# Audience Pulse

A dashboard for exploring TV and replay audiences, built end to end (data, API, web app).

**All data is fictional.** Channels, programmes and figures are invented.

Status: work in progress. Done so far: a deterministic data generator, and its loading into PostgreSQL with row-level security between two fictional organisations. The API handles sign-in with server-side sessions and serves the overview figures of the signed-in organisation. The web app signs users in, in French or English, and shows the three indicators, the daily audience curve and the channel ranking over a chosen period and channel, each chart with a table of the same values. End-to-end and accessibility checks are not in place yet.

See [CLAUDE.md](CLAUDE.md) for the setup and test commands.
