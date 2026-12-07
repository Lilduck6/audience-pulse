"""Deterministic generation of one channel's broadcasts and audience for one day.

Each (seed, channel, day) triple has its own random stream, so a day generated
later is identical to the same day generated as part of a longer period.
"""

import math
import random
from dataclasses import dataclass
from datetime import date, time

from pulse_data.catalog import AGE_GROUPS, CHANNELS, PLATFORMS, PROGRAMMES

DEFAULT_END = date(2026, 11, 30)
DEFAULT_DAYS = 730

_MINUTES_PER_DAY = 1440
_SLOT_LENGTHS = (30, 45, 60, 90)

# Share of the prime-time audience watching during each hour of the day.
_HOUR_CURVE = (
    0.18, 0.12, 0.09, 0.08, 0.08, 0.10, 0.20, 0.35, 0.38, 0.30, 0.28, 0.32,
    0.55, 0.60, 0.42, 0.35, 0.36, 0.45, 0.60, 0.80, 0.95, 1.00, 0.85, 0.45,
)  # fmt: skip

# Typical prime-time viewers per channel.
_BASE_VIEWERS = {
    "azur": 2_400_000,
    "mistral": 1_600_000,
    "horizon": 700_000,
    "pixel": 450_000,
    "agora": 600_000,
    "stade": 800_000,
    "lumen": 900_000,
    "cadence": 250_000,
}

# Audience split by age group, in the order of AGE_GROUPS.
_DEFAULT_AGE_SPLIT = (0.08, 0.18, 0.22, 0.27, 0.25)
_AGE_SPLITS = {
    "pixel": (0.55, 0.15, 0.18, 0.08, 0.04),
    "cadence": (0.10, 0.45, 0.25, 0.13, 0.07),
    "agora": (0.03, 0.12, 0.22, 0.30, 0.33),
}


@dataclass(frozen=True)
class Broadcast:
    """One airing of a programme on a channel."""

    broadcast_id: int
    channel_id: str
    programme_id: int
    air_date: date
    start_time: time
    duration_min: int


@dataclass(frozen=True)
class AudienceRow:
    """Minutes viewed for one broadcast, platform and age group."""

    broadcast_id: int
    platform: str
    age_group: str
    minutes_viewed: int


def generate_day(
    channel_id: str, day: date, seed: int = 42
) -> tuple[list[Broadcast], list[AudienceRow]]:
    """Return the broadcasts (by start time) and audience rows of one channel-day."""
    rng = random.Random(f"{seed}:{channel_id}:{day.isoformat()}")
    channel = next(c for c in CHANNELS if c.channel_id == channel_id)
    programmes = [p for p in PROGRAMMES if p.channel_id == channel_id]
    first_id = day.toordinal() * 10_000 + channel.sort_order * 100

    broadcasts: list[Broadcast] = []
    rows: list[AudienceRow] = []
    start = 0
    while start < _MINUTES_PER_DAY:
        duration = min(rng.choice(_SLOT_LENGTHS), _MINUTES_PER_DAY - start)
        broadcast = Broadcast(
            broadcast_id=first_id + len(broadcasts),
            channel_id=channel_id,
            programme_id=rng.choice(programmes).programme_id,
            air_date=day,
            start_time=time(start // 60, start % 60),
            duration_min=duration,
        )
        broadcasts.append(broadcast)
        rows.extend(_audience_rows(rng, broadcast, start))
        start += duration
    return broadcasts, rows


def _audience_rows(rng: random.Random, broadcast: Broadcast, start: int) -> list[AudienceRow]:
    """Draw the audience of one broadcast and split it by platform and age group."""
    day = broadcast.air_date
    minutes = range(start, start + broadcast.duration_min)
    time_of_day = sum(_HOUR_CURVE[m // 60] for m in minutes) / broadcast.duration_min
    weekend = 1.15 if day.weekday() >= 5 else 1.0
    # Winter evenings are watched more than summer ones.
    season = 1 + 0.18 * math.cos(2 * math.pi * (day.timetuple().tm_yday - 15) / 365)
    noise = rng.uniform(0.85, 1.15)
    # A rare event that makes one broadcast stand out.
    peak = rng.uniform(1.5, 2.2) if rng.random() < 0.02 else 1.0
    viewers = _BASE_VIEWERS[broadcast.channel_id] * time_of_day * weekend * season * noise * peak

    live = viewers * broadcast.duration_min
    totals = dict(zip(PLATFORMS, (live, live * rng.uniform(0.05, 0.25)), strict=True))
    split = _AGE_SPLITS.get(broadcast.channel_id, _DEFAULT_AGE_SPLIT)
    return [
        AudienceRow(broadcast.broadcast_id, platform, age_group, int(total * part))
        for platform, total in totals.items()
        for age_group, part in zip(AGE_GROUPS, split, strict=True)
    ]
