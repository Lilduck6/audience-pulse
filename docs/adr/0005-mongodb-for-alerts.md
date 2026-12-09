# 0005: Keep alerts in MongoDB, one database and account per organisation

Date: 2026-12-08. Status: accepted.

## Context

Alerts and the history of rule changes are small records that are added and never edited.
PostgreSQL would have been enough for them. MongoDB is used here to practise it on that kind of
data, and the cost of a second database server is accepted for that reason.

MongoDB has no equivalent of PostgreSQL row-level security, so keeping organisations apart
([ADR 0001](0001-postgres-row-level-security.md)) had to be decided again.

| Approach | For | Against |
|---|---|---|
| One database, an `org_id` field, one account | Simple | One barrier only: a forgotten filter shows everything |
| **One database and one account per organisation** | The server itself refuses crossing over, and a test can show it | One database and one account to create per organisation |
| One database with filtered views | One database | Views protect reading only |
| One database per organisation, one shared account | No filter to forget | The server refuses nothing |

## Decision

- `pulse_<organisation>` holds that organisation's `alerts` and `rule_journal`. Its `pulse_api`
  account can read both, and add to the history: it cannot change or remove a line of it, and it
  cannot write alerts. Only the maintenance commands write alerts.
- The API chooses the account from the signed-in session, never from the request.
- Rules stay in PostgreSQL, under row-level security: they are data the application edits.
- A rule change is saved only if its history line could be written.
- MongoDB is not needed to start or to read audiences. When it is down, the alerts page says so
  and rule changes are refused.

## Known limits

- The API process holds every organisation's account. This protects against a mistake in a query,
  not against an API that has been taken over.
- It suits a few organisations, not thousands.
- The preparation sends the account passwords to MongoDB over the Docker network without TLS, as
  is the application's traffic. This is for one computer, not for a network shared with others.
- The history line is written before PostgreSQL commits the rule. If that commit failed, or if
  MongoDB added the line but did not answer in time, the line would describe a change that did
  not happen. A change is never saved without its line.
- One rule change at a time per organisation, so that an outage cannot use up the PostgreSQL
  connections of the others. The queue belongs to one API process; several would each have one.
- At most 8 requests of an organisation work on its alerts at once; more are refused at once, so
  that they cannot occupy the server's threads. With 200 requests at once while MongoDB was down,
  the other organisation's overview took at most 0.12 s, against 19.8 s without the limit
  (measured on one computer). The limit is per API process, and would not protect against many
  organisations flooding together. The places are shared by the users of one organisation: while
  8 requests run, a colleague of that organisation is told the alerts are busy.
- Two databases to back up, and nothing keeps the two copies in step
  ([operations](../operations.md)).
- A simulated incident moves the market total that every organisation can read. With the
  generator being public, another organisation could infer it. This follows from the limit of
  ADR 0001 and concerns fictional data.

## Consequences

- Only `data/pulse_data/mongo.py` and `api/pulse_api/alert_store.py` use the MongoDB driver; a
  test enforces it.
- A new organisation needs its database, its account and its `API_MONGO_URL_<ORG>` setting.
