"""Add new days after the loaded ones, then write the alerts they raise."""

import re
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, timedelta

import psycopg

from pulse_data.alerts import Alert, Rule, evaluate
from pulse_data.catalog import CHANNELS
from pulse_data.load import write_days
from pulse_data.mongo import AlertsAdmin

MAX_DAYS_PER_RUN = 366
# The oldest day a condition looks at: the same weekday four weeks earlier.
_HISTORY = timedelta(weeks=4)
# `int()` would also read "4_0", "+40" or " 40": a command that changes data takes plain digits.
_DIGITS = re.compile(r"[0-9]+")


@dataclass(frozen=True)
class Incident:
    """A simulated fall: every minute viewed on one channel, one day, lowered."""

    channel_id: str
    day: date
    drop_percent: int


class AdvanceError(ValueError):
    """The request cannot be carried out; nothing was changed."""


def parse_incident(text: str) -> Incident:
    """Read CHANNEL:DATE:PERCENT, or refuse it."""
    try:
        channel_id, day, percent = text.split(":")
        if not _DIGITS.fullmatch(percent):
            raise ValueError
        incident = Incident(channel_id, date.fromisoformat(day), int(percent))
    except ValueError:
        raise AdvanceError(f"Incident {text!r} is not CHANNEL:DATE:PERCENT.") from None
    if incident.channel_id not in {channel.channel_id for channel in CHANNELS}:
        raise AdvanceError(f"Incident {text!r} names an unknown channel.")
    if not 1 <= incident.drop_percent <= 99:
        raise AdvanceError(f"Incident {text!r} needs a percentage from 1 to 99.")
    return incident


def add_days(
    conn: psycopg.Connection,
    to: date,
    incidents: Sequence[Incident] = (),
    seed: int = 42,
) -> int:
    """Add the days missing up to `to` and return how many; mark them to be evaluated."""
    with conn.transaction():
        # The same lock as `load`: two runs would both add the same days.
        conn.execute("lock table gold.load_batch in exclusive mode")
        row = conn.execute("select max(last_date) from gold.load_batch").fetchone()
        last: date | None = row[0] if row else None
        if last is None:
            raise AdvanceError("There is no data yet: run `load` first.")
        count = (to - last).days
        if count > MAX_DAYS_PER_RUN:
            raise AdvanceError(f"One run adds at most {MAX_DAYS_PER_RUN} days.")
        wanted = _new_incidents(conn, incidents, last, to)
        if count <= 0:
            return 0
        first = last + timedelta(days=1)
        write_days(conn, first, count, seed, drops=wanted)
        conn.cursor().executemany(
            "insert into gold.simulated_incident (air_date, channel_id, drop_percent)"
            " values (%s, %s, %s)",
            [(day, channel_id, percent) for (channel_id, day), percent in wanted.items()],
        )
        # Every organisation can read this row, so it says nothing about incidents.
        conn.execute(
            "insert into gold.load_batch (first_date, last_date, needs_evaluation)"
            " values (%s, %s, true)",
            (first, to),
        )
    return count


def _new_incidents(
    conn: psycopg.Connection, incidents: Sequence[Incident], last: date, to: date
) -> dict[tuple[str, date], int]:
    """Check every incident before anything is written; return those still to apply."""
    wanted: dict[tuple[str, date], int] = {}
    for incident in incidents:
        key = (incident.channel_id, incident.day)
        name = f"{incident.channel_id} on {incident.day}"
        if incident.day > to:
            raise AdvanceError(f"The incident for {name} is after --to.")
        if incident.day <= last:
            recorded = conn.execute(
                "select drop_percent from gold.simulated_incident"
                " where channel_id = %s and air_date = %s",
                key,
            ).fetchone()
            # Repeating a command is accepted; a loaded day is never rewritten.
            if recorded is None or recorded[0] != incident.drop_percent:
                raise AdvanceError(f"The incident for {name} falls on a day already loaded.")
        elif wanted.setdefault(key, incident.drop_percent) != incident.drop_percent:
            raise AdvanceError(f"Two different incidents were given for {name}.")
    return wanted


def evaluate_pending(conn: psycopg.Connection, store: AlertsAdmin) -> int:
    """Apply the active rules to the marked days and return the number of new alerts.

    The marks are removed only once every alert is written, so a failed run is resumed.
    """
    batches = conn.execute(
        "select batch_id, first_date, last_date from gold.load_batch"
        " where needs_evaluation order by batch_id"
    ).fetchall()
    if not batches:
        return 0
    alerts: dict[str, list[Alert]] = {}
    for rule in _active_rules(conn):
        for _, first, last in batches:
            minutes = _live_minutes(conn, rule, first - _HISTORY, last)
            for offset in range((last - first).days + 1):
                alert = evaluate(rule, first + timedelta(days=offset), minutes)
                if alert:
                    alerts.setdefault(rule.org_id, []).append(alert)
    created = sum(store.save_alerts(org_id, found) for org_id, found in alerts.items())
    conn.execute(
        "update gold.load_batch set needs_evaluation = false where batch_id = any(%s)",
        ([batch_id for batch_id, _, _ in batches],),
    )
    return created


def _active_rules(conn: psycopg.Connection) -> list[Rule]:
    """Return the rules to apply, each with the channel of its own organisation."""
    rows = conn.execute(
        "select r.rule_id::text, r.org_id, r.channel_id, c.name, r.drop_percent"
        " from app.alert_rule r"
        " join gold.channel c on c.channel_id = r.channel_id and c.org_id = r.org_id"
        " where r.active order by r.org_id, r.channel_id, r.drop_percent"
    ).fetchall()
    return [Rule(*row) for row in rows]


def _live_minutes(conn: psycopg.Connection, rule: Rule, first: date, last: date) -> dict[date, int]:
    """Return the live minutes of the rule's channel, by day."""
    # The owner is not subject to row-level security: the organisation filter is here.
    rows = conn.execute(
        "select air_date, live_minutes from gold.daily_channel"
        " where channel_id = %s and org_id = %s and air_date between %s and %s",
        (rule.channel_id, rule.org_id, first, last),
    ).fetchall()
    return dict(rows)
