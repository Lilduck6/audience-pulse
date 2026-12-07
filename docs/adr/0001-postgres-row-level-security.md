# 0001: Isolate organisations with PostgreSQL row-level security

Date: 2026-12-07. Status: accepted.

## Context

Two client organisations share one database. The worst failure of this application would be
one of them seeing the other's data. A filter in each query is easy to forget.

## Decision

- Every query filters on the organisation, **and** row-level security enforces it again in the
  database.
- The API connects as `pulse_app`: it owns nothing, cannot bypass row-level security, and has
  only the privileges it needs.
- The current organisation is set with `set_config('app.org_id', ..., true)`, local to one
  transaction, so it cannot survive in a pooled connection. Without it, no row matches.
- The tables the application reads (`daily_channel`, `daily_market`) are ordinary tables filled
  by the loader, not materialised views: PostgreSQL does not apply row-level security to those.
- `daily_market` is readable by every organisation. It is the total of all eight channels.
  Two channels belong to nobody, so subtracting your own channels does not give you the other
  organisation's **exact** total.
- Alert rules (`app.alert_rule`) are the first table the application writes organisation data to.
  The same policy applies to writing. The application chooses only the organisation, channel and
  threshold of a new rule, may update only its `active` column, and a foreign key on (channel,
  organisation) refuses a rule on another organisation's channel.

## Known limit: the other organisation can be estimated

The rest of the market (total minus your channels) is mostly the other organisation. On the
generated data over 730 days, the other organisation was on average 75 % (seen from Boréal)
and 77 % (seen from Sextant) of that rest, with a standard deviation under 1 point. So its daily
total can be estimated closely.

This is accepted, not solved. Showing an audience share gives the market total away in any case
(your own audience divided by your share), and TV audience figures are market-wide by nature.
The generated channels also follow the same daily and seasonal curves, which makes the estimate
tighter than it would be with independent channels. No per-channel figure of the other
organisation is readable.

## Consequences

- A query that forgets its filter returns nothing extra.
- This does **not** protect against SQL injection: `pulse_app` can set `app.org_id` itself.
  Queries must stay parameterised.
- Tests pin the exact privileges of `pulse_app`; a new grant has to change the test.
- The migration sets role attributes that need a superuser. A managed database whose owner is
  not one would need this adapted (not tested).
- `pulse_owner` bypasses these rules (in Docker it is a superuser). Only migrations and the
  loader use it; the API must never receive its connection string.
- Programme and broadcast detail is not granted to `pulse_app`. Opening it later needs its own
  policies and tests.
- `daily_channel.org_id` repeats `channel.org_id`. The loader keeps them equal, and a test
  checks it. Changing a channel's owner requires reloading the aggregates.
- A channel that has alert rules cannot change owner until those rules are deleted.
