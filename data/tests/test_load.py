"""Loading the fictional data into PostgreSQL."""

from datetime import date

import psycopg
import pytest

from pulse_data import load as load_module
from pulse_data.__main__ import main
from pulse_data.catalog import CHANNELS, PROGRAMMES
from pulse_data.load import AlreadyLoadedError, load
from pulse_data.mongo import AlertsAdmin
from pulse_data.tenants import CHANNEL_OWNERS, ORGANISATIONS

END = date(2026, 11, 30)


def _count(conn: psycopg.Connection, table: str) -> int:
    row = conn.execute(f"select count(*) from {table}").fetchone()
    assert row is not None
    return int(row[0])


def test_every_channel_has_an_owner_entry_and_two_have_no_owner() -> None:
    assert set(CHANNEL_OWNERS) == {c.channel_id for c in CHANNELS}
    assert {o.org_id for o in ORGANISATIONS} == {"boreal", "sextant"}
    owned = {
        o: sorted(c for c, v in CHANNEL_OWNERS.items() if v == o)
        for o in ("boreal", "sextant", None)
    }
    assert owned == {
        "boreal": ["azur", "horizon", "pixel"],
        "sextant": ["agora", "lumen", "mistral"],
        None: ["cadence", "stade"],
    }


def test_load_fills_catalogue_and_aggregates(owner_conn: psycopg.Connection) -> None:
    broadcasts = load(owner_conn, end=END, days=3)

    assert broadcasts == _count(owner_conn, "gold.broadcast") > 0
    assert _count(owner_conn, "gold.audience") == broadcasts * 10
    assert _count(owner_conn, "gold.channel") == len(CHANNELS)
    assert _count(owner_conn, "gold.programme") == len(PROGRAMMES)
    row = owner_conn.execute(
        "select count(*), min(air_date), max(air_date) from gold.daily_channel"
    ).fetchone()
    assert row == (24, date(2026, 11, 28), END)


def test_aggregates_match_the_detail(owner_conn: psycopg.Connection) -> None:
    load(owner_conn, end=END, days=2)

    mismatches = owner_conn.execute(
        """
        select d.air_date, d.channel_id
        from gold.daily_channel d
        join gold.channel c using (channel_id)
        join (
            select b.air_date, b.channel_id,
                   sum(a.minutes_viewed) filter (where a.platform = 'live') as live,
                   sum(a.minutes_viewed) filter (where a.platform = 'replay7') as replay
            from gold.broadcast b join gold.audience a using (broadcast_id)
            group by b.air_date, b.channel_id
        ) x using (air_date, channel_id)
        where d.live_minutes <> x.live or d.replay_minutes <> x.replay
              or d.org_id is distinct from c.org_id
        """
    ).fetchall()
    assert mismatches == []
    market = owner_conn.execute(
        "select m.air_date from gold.daily_market m where m.live_minutes <>"
        " (select sum(live_minutes) from gold.daily_channel d where d.air_date = m.air_date)"
    ).fetchall()
    assert market == []
    assert _count(owner_conn, "gold.daily_market") == 2


def test_second_load_refused_without_reset(owner_conn: psycopg.Connection) -> None:
    load(owner_conn, end=END, days=1)

    with pytest.raises(AlreadyLoadedError):
        load(owner_conn, end=END, days=1)

    load(owner_conn, end=END, days=1, reset=True)
    assert _count(owner_conn, "gold.load_batch") == 1


def test_a_failed_reload_keeps_the_previous_data(
    owner_conn: psycopg.Connection, monkeypatch: pytest.MonkeyPatch
) -> None:
    load(owner_conn, end=END, days=1)
    before = _count(owner_conn, "gold.audience")

    def broken(*args: object, **kwargs: object) -> None:
        raise RuntimeError("generator failed")

    monkeypatch.setattr(load_module, "generate_day", broken)
    with pytest.raises(RuntimeError):
        load(owner_conn, end=END, days=1, reset=True)

    assert _count(owner_conn, "gold.audience") == before
    assert _count(owner_conn, "gold.load_batch") == 1


def test_load_refuses_less_than_one_day(owner_conn: psycopg.Connection) -> None:
    with pytest.raises(ValueError):
        load(owner_conn, end=END, days=0)
    assert _count(owner_conn, "gold.load_batch") == 0


def test_command_line_loads_then_reports_existing_data(
    owner_conn: psycopg.Connection,
    test_database_url: str,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    mongo_admin_url: str,
    mongo_clean: AlertsAdmin,
) -> None:
    monkeypatch.setenv("DATABASE_URL", test_database_url)
    # Only --reset needs MongoDB: it removes the alerts of the replaced data.
    monkeypatch.setenv("MONGO_ADMIN_URL", mongo_admin_url)
    monkeypatch.setenv("PULSE_MONGO_PREFIX", "pulse_test")
    arguments = ["load", "--days", "1", "--end", "2026-11-30"]

    assert main(arguments) == 0
    assert main(arguments) == 1
    assert "--reset" in capsys.readouterr().err
    assert main([*arguments, "--if-empty"]) == 0
    assert main([*arguments, "--reset"]) == 0
    assert _count(owner_conn, "gold.load_batch") == 1


def test_command_line_requires_a_database(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)

    assert main(["load"]) == 2
    assert "DATABASE_URL" in capsys.readouterr().err
