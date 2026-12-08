# What the figures mean

Every channel broadcasts 1440 minutes a day. The source figures are **minutes viewed**: live,
and replay within seven days. "Days" are the days that have data inside the period.

| Figure | Definition |
|---|---|
| Average audience | Live minutes of the selection ÷ (days × 1440): the number of people watching at an average minute. With no channel chosen, the organisation's channels added together |
| Audience share | A channel's live minutes ÷ the live minutes of all eight channels of the market, on the same days. Shown only when one channel is chosen. Replay is not part of it |
| Hours viewed | Live hours plus replay hours |
| Daily curve | The average audience of each day |
| Ranking | The average audience of each of the organisation's channels, largest first |

## Rules

- A figure over a period is computed from the minutes of the period, never as an average of
  daily figures.
- Live hours and replay hours are each rounded, then added, so the figures on screen add up.
- Without a period, the last 28 days available in the data are shown. With only a start date,
  28 days from it; with only an end date, the 28 days ending there.

## Alerts

A rule watches one channel with a threshold from 1 to 90 %. For each new day:

- the day's audience is its live minutes ÷ 1440;
- the reference is the average of the same weekday one, two, three and four weeks earlier;
  if one of the four is missing, there is no alert;
- an alert is raised when the fall from the reference is **strictly greater** than the
  threshold. The comparison is made on whole minutes, without intermediate rounding.

Only live viewing counts; replay does not. The days of the initial load are never evaluated,
only the days added afterwards, with the rules that are active when they are evaluated.

`python -m pulse_data advance --to DATE` adds the missing days up to that date, at most 366 at
a time, then evaluates them. Running it again changes nothing.

### Simulated incident

`--incident CHANNEL:DATE:PERCENT` lowers every minute viewed (live and replay) on one channel,
on one of the days being added. **The fall is invented to demonstrate the alerts**: no real
channel or audience is involved.

Limits:

- the market total of that day falls too, so every organisation's audience shares of that day
  move (see ADR 0001). The generator is public and repeatable, so a user of another
  organisation who also has the source code could work out which channel was lowered and by
  how much. The figures are invented; with real data, a market total would need protection
  of its own;
- the lowered day stays in the reference of the same weekday for the next four weeks, which
  can hide a further fall.
