# 0002: Audience alerts

Status: done in 0.2.0 (PULSE-13 to PULSE-19, then PULSE-23). The criteria are covered by automated tests; what is not
verified is listed at the end.

As a programming manager of a client organisation, I want to be warned when the audience of one
of my channels drops sharply, so that I can react the next day.

## Acceptance criteria

1. An administrator creates, activates, deactivates and deletes rules: one of the organisation's
   channels and a drop threshold from 1 to 90 %.
2. A day raises an alert when a channel's average live audience is more than the threshold below
   the average of the four previous same weekdays; with fewer than four, none.
3. Adding new days evaluates the active rules on those days only; running it again creates no
   duplicate.
4. Every signed-in user of the organisation sees its alerts, newest first, each with a link to
   the overview of that day.
5. The administrator sees who changed which rule and when.
6. No organisation can see or change another's rules, alerts or history.
7. A simulated incident is declared as simulated wherever it is shown or documented.
8. When the alert storage is down, the overview still works, the alerts page says so, and rule
   changes are refused.
9. French and English, keyboard use, loading, empty and error states.

## Out of scope

A scheduler, e-mail, editing a rule, alerts on past days, read or unread marks, pagination.

## Known limit

Only live audience is compared. In this simulation the 7-day replay of a day is known as soon as
the day arrives, which would be impossible in reality.

## Not verified

- A screen reader. Accessibility is checked automatically and by keyboard on one journey.
- The alerts page says that all its figures, drops included, are invented. It does not single
  out the alerts that come from a simulated incident: the API cannot read that record.
- Many organisations, many rules or many alerts: the lists are not paginated and nothing was
  measured under load.
- Recovery of the alert databases into an empty server.
