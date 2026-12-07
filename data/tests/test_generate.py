"""Behaviour of the deterministic fictional audience generator."""

from datetime import date, timedelta

from pulse_data.catalog import AGE_GROUPS, CHANNELS, PLATFORMS, PROGRAMMES
from pulse_data.generate import generate_day

DAY = date(2026, 11, 7)


def test_catalog_has_eight_channels_each_with_programmes() -> None:
    assert len({c.channel_id for c in CHANNELS}) == 8
    assert {p.channel_id for p in PROGRAMMES} == {c.channel_id for c in CHANNELS}
    assert len({p.programme_id for p in PROGRAMMES}) == len(PROGRAMMES)


def test_each_channel_day_fills_exactly_1440_minutes() -> None:
    for c in CHANNELS:
        broadcasts, _ = generate_day(c.channel_id, DAY)
        assert sum(b.duration_min for b in broadcasts) == 1440


def test_broadcasts_follow_each_other_from_midnight() -> None:
    broadcasts, _ = generate_day("azur", DAY)
    clock = 0
    for b in broadcasts:
        assert b.start_time.hour * 60 + b.start_time.minute == clock
        clock += b.duration_min


def test_same_seed_gives_same_data_and_other_seed_differs() -> None:
    assert generate_day("azur", DAY, seed=42) == generate_day("azur", DAY, seed=42)
    assert generate_day("azur", DAY, seed=42) != generate_day("azur", DAY, seed=43)


def test_every_broadcast_has_all_platform_age_rows_and_no_negative() -> None:
    broadcasts, rows = generate_day("azur", DAY)
    assert len(rows) == len(broadcasts) * len(PLATFORMS) * len(AGE_GROUPS)
    assert all(r.minutes_viewed >= 0 for r in rows)


def test_broadcast_ids_are_unique_across_channels_and_days() -> None:
    ids = [
        b.broadcast_id
        for c in CHANNELS
        for d in (DAY, DAY + timedelta(1))
        for b in generate_day(c.channel_id, d)[0]
    ]
    assert len(ids) == len(set(ids))


def test_programmes_belong_to_the_broadcasting_channel() -> None:
    owner = {p.programme_id: p.channel_id for p in PROGRAMMES}
    broadcasts, _ = generate_day("azur", DAY)
    assert all(owner[b.programme_id] == "azur" for b in broadcasts)


def test_prime_time_beats_night() -> None:
    broadcasts, rows = generate_day("azur", DAY)

    def per_minute(hour: int) -> float:
        broadcast = next(b for b in reversed(broadcasts) if b.start_time.hour <= hour)
        viewed = sum(
            r.minutes_viewed
            for r in rows
            if r.broadcast_id == broadcast.broadcast_id and r.platform == "live"
        )
        return viewed / broadcast.duration_min

    assert per_minute(21) > 3 * per_minute(3)
