# 0001: Audience overview

Status: in progress. The API serves the figures (PULSE-6), the web app handles sign-in and the URL filters (PULSE-7) shows the indicators with their states (PULSE-8), and draws the daily curve and the ranking with their tables (PULSE-9); the end-to-end and accessibility checks are still to be done (PULSE-10).

As a programming manager of a client organisation, I want to see how the audience of my
channels evolves over a period, so that I can prepare decisions on the schedule.

## Acceptance criteria

1. Only a signed-in user sees data, and only the channels of their organisation.
2. The page shows three indicators (average audience, audience share, hours viewed), a daily
   audience curve and a ranking of the organisation's channels.
3. The period and channel filters are in the URL: opening the link gives the same view.
4. An invalid URL parameter, or a channel of another organisation, falls back to the default
   view without failing.
5. Without a period, the last 28 days **available in the data** are shown.
6. Audience share is shown only when one channel is selected.
7. Loading, empty and error states are shown; the error state offers to retry.
8. When the session expires, the user signs in again and returns to the requested view.
9. Everything works with a keyboard, and each chart has a table giving the same values.
10. The interface is available in French and English.

## Out of scope

Programme drill-down, data export, alerts.

## Definitions

- **Average audience**: live minutes viewed divided by the minutes of the days that have data.
- **Audience share**: a channel's live minutes divided by the live minutes of the whole market
  on the same days. Replay is not part of it.
- **Hours viewed**: live hours plus 7-day replay hours.
