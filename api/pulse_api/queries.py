"""The SQL of the data routes.

Every query filters on the organisation, even though row-level security does it too: either
barrier alone must be enough.
"""

from datetime import date, datetime
from typing import NamedTuple

import psycopg
from psycopg.rows import class_row


class ChannelRow(NamedTuple):
    """A channel of the organisation."""

    channel_id: str
    name: str


class DailyRow(NamedTuple):
    """One day of one channel, with the whole market's live minutes that day."""

    channel_id: str
    name: str
    air_date: date
    live_minutes: int
    replay_minutes: int
    market_minutes: int


def own_channels(conn: psycopg.Connection, org_id: str) -> list[ChannelRow]:
    """List the organisation's channels in catalogue order."""
    with conn.cursor(row_factory=class_row(ChannelRow)) as cursor:
        return cursor.execute(
            "select channel_id, name from gold.channel where org_id = %s order by sort_order",
            (org_id,),
        ).fetchall()


def available_dates(conn: psycopg.Connection, org_id: str) -> tuple[date | None, date | None]:
    """First and last day for which the organisation has data."""
    row = conn.execute(
        "select min(air_date), max(air_date) from gold.daily_channel where org_id = %s",
        (org_id,),
    ).fetchone()
    assert row is not None, "an aggregate always returns one row"
    return row[0], row[1]


def last_loaded_at(conn: psycopg.Connection) -> datetime | None:
    """When the data was last loaded. The same for every organisation."""
    row = conn.execute("select max(loaded_at) from gold.load_batch").fetchone()
    assert row is not None, "an aggregate always returns one row"
    loaded_at: datetime | None = row[0]
    return loaded_at


def daily_rows(conn: psycopg.Connection, org_id: str, first: date, last: date) -> list[DailyRow]:
    """Every day of every channel of the organisation within the period, oldest first."""
    with conn.cursor(row_factory=class_row(DailyRow)) as cursor:
        return cursor.execute(
            "select d.channel_id, c.name, d.air_date, d.live_minutes, d.replay_minutes,"
            " m.live_minutes as market_minutes"
            " from gold.daily_channel d"
            " join gold.channel c on c.channel_id = d.channel_id and c.org_id = d.org_id"
            " join gold.daily_market m on m.air_date = d.air_date"
            " where d.org_id = %s and d.air_date between %s and %s"
            " order by d.air_date, c.sort_order",
            (org_id, first, last),
        ).fetchall()
