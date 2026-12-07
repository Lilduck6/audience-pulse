"""The figures of the overview screen, always for the signed-in user's organisation."""

from collections import defaultdict
from datetime import date, timedelta
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, Request

from pulse_api import queries
from pulse_api.auth import SignedIn
from pulse_api.db import Database
from pulse_api.queries import DailyRow
from pulse_api.schemas import ChannelInfo, DailyPoint, Kpis, Meta, Overview, RankingEntry

_DEFAULT_DAYS = 28
_MINUTES_PER_DAY = 24 * 60

router = APIRouter(prefix="/api/v1", tags=["audience"])


def _shift(day: date, days: int) -> date:
    """Move a date, stopping at the first or last date that exists."""
    try:
        return day + timedelta(days=days)
    except OverflowError:
        return date.max if days > 0 else date.min


def _period(first: date | None, last: date | None, latest: date | None) -> tuple[date, date] | None:
    """Complete the requested bounds to a period, or None when there is nothing to anchor it."""
    span = _DEFAULT_DAYS - 1
    if first is None:
        last = last or latest
        return None if last is None else (_shift(last, -span), last)
    return first, last or _shift(first, span)


def _average_audience(rows: list[DailyRow]) -> int:
    """Average number of people watching live at any minute, over the days present."""
    days = len({row.air_date for row in rows})
    return round(sum(row.live_minutes for row in rows) / (days * _MINUTES_PER_DAY))


def _market_share(rows: list[DailyRow]) -> float | None:
    """Share of the market's live minutes, for the rows of one channel."""
    market = sum(row.market_minutes for row in rows)
    return sum(row.live_minutes for row in rows) / market if market else None


def _kpis(rows: list[DailyRow], one_channel: bool) -> Kpis | None:
    """The indicators of the selected rows. A share only makes sense for one channel."""
    if not rows:
        return None
    live_hours = round(sum(row.live_minutes for row in rows) / 60)
    replay_hours = round(sum(row.replay_minutes for row in rows) / 60)
    return Kpis(
        average_audience=_average_audience(rows),
        market_share=_market_share(rows) if one_channel else None,
        # Added after rounding, so that the figures on screen add up.
        hours_viewed=live_hours + replay_hours,
        live_hours=live_hours,
        replay_hours=replay_hours,
    )


def _daily(rows: list[DailyRow]) -> list[DailyPoint]:
    """One point per day, adding up the channels."""
    by_day: defaultdict[date, list[DailyRow]] = defaultdict(list)
    for row in rows:
        by_day[row.air_date].append(row)
    return [
        DailyPoint(date=day, average_audience=_average_audience(of_day))
        for day, of_day in sorted(by_day.items())
    ]


def _ranking(rows: list[DailyRow]) -> list[RankingEntry]:
    """The channels, largest average audience first."""
    by_channel: defaultdict[str, list[DailyRow]] = defaultdict(list)
    for row in rows:
        by_channel[row.channel_id].append(row)
    entries = [
        RankingEntry(
            channel_id=channel_id,
            name=of_channel[0].name,
            average_audience=_average_audience(of_channel),
            market_share=_market_share(of_channel),
        )
        for channel_id, of_channel in by_channel.items()
    ]
    return sorted(entries, key=lambda e: (-e.average_audience, e.channel_id))


@router.get("/meta")
def meta(request: Request, user: SignedIn) -> Meta:
    """What the filters can offer: the organisation's channels and the dates with data."""
    database: Database = request.app.state.database
    with database.org_transaction(user.org_id) as conn:
        channels = queries.own_channels(conn, user.org_id)
        first, last = queries.available_dates(conn, user.org_id)
        loaded_at = queries.last_loaded_at(conn)
    return Meta(
        channels=[ChannelInfo(id=c.channel_id, name=c.name) for c in channels],
        first_date=first,
        last_date=last,
        last_loaded_at=loaded_at,
    )


@router.get("/overview")
def overview(
    request: Request,
    user: SignedIn,
    first: Annotated[date | None, Query(alias="from")] = None,
    last: Annotated[date | None, Query(alias="to")] = None,
    # A NUL character cannot be sent to PostgreSQL.
    channel: Annotated[
        str | None, Query(min_length=1, max_length=64, pattern=r"^[^\x00]+$")
    ] = None,
) -> Overview:
    """Indicators, daily curve and ranking over a period, optionally for one channel."""
    if first and last and first > last:
        raise HTTPException(422, "invalid_period")
    database: Database = request.app.state.database
    with database.org_transaction(user.org_id) as conn:
        if channel is not None:
            owned = {c.channel_id for c in queries.own_channels(conn, user.org_id)}
            # Another organisation's channel and a channel that does not exist answer alike.
            if channel not in owned:
                raise HTTPException(422, "unknown_channel")
        period = _period(first, last, queries.available_dates(conn, user.org_id)[1])
        rows = queries.daily_rows(conn, user.org_id, *period) if period else []
    selected = [row for row in rows if channel in (None, row.channel_id)]
    return Overview(
        from_=period[0] if period else None,
        to=period[1] if period else None,
        channel=channel,
        kpis=_kpis(selected, one_channel=channel is not None),
        daily=_daily(selected),
        ranking=_ranking(rows),
    )
