"""Fill the gold schema with the fictional data, in a single transaction."""

from collections.abc import Iterator, Mapping
from dataclasses import replace
from datetime import date, timedelta

import psycopg

from pulse_data.catalog import CHANNELS, PROGRAMMES
from pulse_data.generate import AudienceRow, Broadcast, generate_day
from pulse_data.tenants import CHANNEL_OWNERS, ORGANISATIONS

_DAYS_PER_CHUNK = 30


class AlreadyLoadedError(Exception):
    """Raised when data exists and no reset was asked for."""


def load(
    conn: psycopg.Connection, end: date, days: int, seed: int = 42, reset: bool = False
) -> int:
    """Load `days` days ending on `end` and return the number of broadcasts.

    Everything happens in one transaction: a failure leaves the database as it was.
    """
    if days < 1:
        raise ValueError("days must be at least 1")
    with conn.transaction():
        # Two loads at once would both see an empty database.
        conn.execute("lock table gold.load_batch in exclusive mode")
        if conn.execute("select 1 from gold.load_batch limit 1").fetchone():
            if not reset:
                raise AlreadyLoadedError("data is already loaded")
            conn.execute(
                "truncate gold.audience, gold.broadcast, gold.daily_channel,"
                " gold.daily_market, gold.simulated_incident, gold.load_batch restart identity"
            )
        _upsert_catalogue(conn)
        first = end - timedelta(days=days - 1)
        total = write_days(conn, first, days, seed)
        conn.execute(
            "insert into gold.load_batch (first_date, last_date) values (%s, %s)", (first, end)
        )
    return total


def write_days(
    conn: psycopg.Connection,
    first: date,
    days: int,
    seed: int,
    drops: Mapping[tuple[str, date], int] | None = None,
) -> int:
    """Generate and store `days` days from `first`, and return the number of broadcasts.

    `drops` lowers, by a percentage, the minutes of a (channel, day). The caller holds
    the transaction.
    """
    total = 0
    for broadcasts, rows in _chunks(first, days, seed):
        _copy(conn, broadcasts, _lowered(broadcasts, rows, drops or {}))
        total += len(broadcasts)
    _aggregate(conn, since=first)
    return total


def _lowered(
    broadcasts: list[Broadcast], rows: list[AudienceRow], drops: Mapping[tuple[str, date], int]
) -> list[AudienceRow]:
    """Apply the simulated falls to the generated rows; the generator stays untouched."""
    hit = {
        b.broadcast_id: drops[b.channel_id, b.air_date]
        for b in broadcasts
        if (b.channel_id, b.air_date) in drops
    }
    return [
        replace(r, minutes_viewed=r.minutes_viewed * (100 - hit[r.broadcast_id]) // 100)
        if r.broadcast_id in hit
        else r
        for r in rows
    ]


def _upsert_catalogue(conn: psycopg.Connection) -> None:
    """Insert or refresh organisations, channels and programmes."""
    cursor = conn.cursor()
    cursor.executemany(
        "insert into gold.organisation (org_id, name) values (%s, %s)"
        " on conflict (org_id) do update set name = excluded.name",
        [(o.org_id, o.name) for o in ORGANISATIONS],
    )
    cursor.executemany(
        "insert into gold.channel (channel_id, name, sort_order, org_id) values (%s, %s, %s, %s)"
        " on conflict (channel_id) do update set name = excluded.name,"
        " sort_order = excluded.sort_order, org_id = excluded.org_id",
        [(c.channel_id, c.name, c.sort_order, CHANNEL_OWNERS[c.channel_id]) for c in CHANNELS],
    )
    cursor.executemany(
        "insert into gold.programme (programme_id, channel_id, title, genre)"
        " values (%s, %s, %s, %s) on conflict (programme_id) do update set"
        " channel_id = excluded.channel_id, title = excluded.title, genre = excluded.genre",
        [(p.programme_id, p.channel_id, p.title, p.genre) for p in PROGRAMMES],
    )


def _chunks(
    first: date, days: int, seed: int
) -> Iterator[tuple[list[Broadcast], list[AudienceRow]]]:
    """Generate the period a few weeks at a time, to keep memory use flat."""
    for start in range(0, days, _DAYS_PER_CHUNK):
        broadcasts: list[Broadcast] = []
        rows: list[AudienceRow] = []
        for offset in range(start, min(start + _DAYS_PER_CHUNK, days)):
            for channel in CHANNELS:
                day = first + timedelta(days=offset)
                day_broadcasts, day_rows = generate_day(channel.channel_id, day, seed)
                broadcasts.extend(day_broadcasts)
                rows.extend(day_rows)
        yield broadcasts, rows


def _copy(conn: psycopg.Connection, broadcasts: list[Broadcast], rows: list[AudienceRow]) -> None:
    """Bulk insert broadcasts, then their audience rows."""
    cursor = conn.cursor()
    with cursor.copy(
        "copy gold.broadcast (broadcast_id, channel_id, programme_id, air_date, start_time,"
        " duration_min) from stdin"
    ) as copy:
        for b in broadcasts:
            copy.write_row(
                (b.broadcast_id, b.channel_id, b.programme_id, b.air_date, b.start_time,
                 b.duration_min)
            )  # fmt: skip
    with cursor.copy(
        "copy gold.audience (broadcast_id, platform, age_group, minutes_viewed) from stdin"
    ) as copy:
        for r in rows:
            copy.write_row((r.broadcast_id, r.platform, r.age_group, r.minutes_viewed))


def _aggregate(conn: psycopg.Connection, since: date) -> None:
    """Fill the two daily tables the application reads, for the days from `since`."""
    conn.execute(
        """
        insert into gold.daily_channel
            (air_date, channel_id, org_id, live_minutes, replay_minutes)
        select b.air_date, b.channel_id, c.org_id,
               coalesce(sum(a.minutes_viewed) filter (where a.platform = 'live'), 0),
               coalesce(sum(a.minutes_viewed) filter (where a.platform = 'replay7'), 0)
        from gold.broadcast b
        join gold.channel c using (channel_id)
        join gold.audience a using (broadcast_id)
        where b.air_date >= %s
        group by b.air_date, b.channel_id, c.org_id
        """,
        (since,),
    )
    conn.execute(
        "insert into gold.daily_market (air_date, live_minutes)"
        " select air_date, sum(live_minutes) from gold.daily_channel"
        " where air_date >= %s group by air_date",
        (since,),
    )
