"""Adding days, simulating an incident and writing the alerts it raises."""

from datetime import date, timedelta
from typing import Any

import psycopg
import pytest

from pulse_data import advance as advance_module
from pulse_data.__main__ import main
from pulse_data.advance import (
    MAX_DAYS_PER_RUN,
    AdvanceError,
    Incident,
    add_days,
    evaluate_pending,
    parse_incident,
)
from pulse_data.alerts import Alert
from pulse_data.load import load
from pulse_data.mongo import ALERTS, JOURNAL, AlertsAdmin, AlertsUnavailableError

END = date(2026, 11, 30)
DAY_1 = date(2026, 12, 1)
DAY_2 = date(2026, 12, 2)
INCIDENT = Incident("azur", DAY_1, 40)
ADVANCE = ["advance", "--to", "2026-12-01", "--incident", "azur:2026-12-01:40"]
RESET = ["load", "--days", "35", "--end", "2026-11-30", "--reset"]
# Where nothing listens.
_NOWHERE = "127.0.0.1:1/pulse?connect_timeout=2"


@pytest.fixture
def loaded(owner_conn: psycopg.Connection) -> psycopg.Connection:
    """Five weeks of data and one rule in each organisation."""
    load(owner_conn, end=END, days=35)
    owner_conn.execute(
        "insert into app.alert_rule (org_id, channel_id, drop_percent)"
        " values ('boreal', 'azur', 25), ('sextant', 'mistral', 25)"
    )
    return owner_conn


@pytest.fixture
def environment(
    monkeypatch: pytest.MonkeyPatch,
    test_database_url: str,
    mongo_admin_url: str,
    mongo_clean: AlertsAdmin,
) -> AlertsAdmin:
    """Point the command at the test databases, and return the emptied alert store."""
    monkeypatch.setenv("DATABASE_URL", test_database_url)
    monkeypatch.setenv("MONGO_ADMIN_URL", mongo_admin_url)
    monkeypatch.setenv("PULSE_MONGO_PREFIX", "pulse_test")
    return mongo_clean


def _alerts(store: AlertsAdmin, org_id: str) -> list[dict[str, Any]]:
    return list(store.database(org_id)[ALERTS].find({}, {"_id": 0}))


def _daily(conn: psycopg.Connection) -> dict[tuple[date, str], tuple[int, int]]:
    rows = conn.execute(
        "select air_date, channel_id, live_minutes, replay_minutes from gold.daily_channel"
        " where air_date > %s",
        (END,),
    ).fetchall()
    return {(row[0], row[1]): (row[2], row[3]) for row in rows}


def _market(conn: psycopg.Connection) -> list[tuple[Any, ...]]:
    return conn.execute(
        "select air_date, live_minutes from gold.daily_market order by air_date"
    ).fetchall()


def _state(conn: psycopg.Connection) -> tuple[Any, ...]:
    row = conn.execute(
        "select (select max(air_date) from gold.daily_channel),"
        " (select count(*) from gold.load_batch),"
        " (select count(*) from gold.broadcast),"
        " (select count(*) from gold.simulated_incident)"
    ).fetchone()
    assert row is not None
    return tuple(row)


def _marks(conn: psycopg.Connection) -> list[tuple[Any, ...]]:
    return conn.execute(
        "select first_date, last_date, needs_evaluation from gold.load_batch order by batch_id"
    ).fetchall()


def test_added_days_are_those_a_longer_load_would_have_made(loaded: psycopg.Connection) -> None:
    assert add_days(loaded, DAY_2) == 2
    added, market = _daily(loaded), _market(loaded)

    load(loaded, end=DAY_2, days=37, reset=True)

    assert len(added) == 16
    assert added == _daily(loaded)
    assert market == _market(loaded)


def test_incident_lowers_that_channel_that_day_only(loaded: psycopg.Connection) -> None:
    add_days(loaded, DAY_2)
    normal = _daily(loaded)
    load(loaded, end=END, days=35, reset=True)

    add_days(loaded, DAY_2, [INCIDENT])
    lowered = _daily(loaded)

    hit = (DAY_1, "azur")
    for before, after in zip(normal[hit], lowered[hit], strict=True):
        assert 0.59 < after / before < 0.61
    assert {k: v for k, v in lowered.items() if k != hit} == {
        k: v for k, v in normal.items() if k != hit
    }
    market = dict(_market(loaded))
    assert market[DAY_1] == sum(live for (day, _), (live, _) in lowered.items() if day == DAY_1)


def test_incident_is_recorded_only_in_the_private_table(loaded: psycopg.Connection) -> None:
    add_days(loaded, DAY_1, [INCIDENT])

    rows = loaded.execute(
        "select air_date, channel_id, drop_percent from gold.simulated_incident"
    ).fetchall()
    assert rows == [(DAY_1, "azur", 40)]
    assert _marks(loaded)[-1] == (DAY_1, DAY_1, True)


def test_the_alert_goes_to_the_owning_database_only(
    loaded: psycopg.Connection, environment: AlertsAdmin
) -> None:
    add_days(loaded, DAY_1, [INCIDENT])

    assert evaluate_pending(loaded, environment) == 1

    [alert] = _alerts(environment, "boreal")
    assert _alerts(environment, "sextant") == []
    rule = loaded.execute("select rule_id::text from app.alert_rule where org_id = 'boreal'")
    assert alert["rule_id"] == rule.fetchone()[0]  # type: ignore[index]
    assert (alert["org_id"], alert["date"], alert["channel_id"]) == ("boreal", "2026-12-01", "azur")
    assert (alert["channel_name"], alert["drop_percent"]) == ("Azur 1", 25)
    assert alert["average_audience"] < alert["reference_audience"]
    assert 0.25 < alert["drop"] < 1
    assert alert["created_at"] is not None


def test_evaluating_a_day_twice_keeps_one_alert(
    loaded: psycopg.Connection, environment: AlertsAdmin
) -> None:
    add_days(loaded, DAY_1, [INCIDENT])
    evaluate_pending(loaded, environment)
    first = _alerts(environment, "boreal")
    loaded.execute(
        "update gold.load_batch set needs_evaluation = true where first_date > %s", (END,)
    )

    assert evaluate_pending(loaded, environment) == 0
    assert _alerts(environment, "boreal") == first


def test_running_the_same_command_again_changes_nothing(
    loaded: psycopg.Connection, environment: AlertsAdmin, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(ADVANCE) == 0
    assert "Added 1 day" in capsys.readouterr().out
    state = _state(loaded)

    assert main(ADVANCE) == 0

    assert "Added 0 days" in capsys.readouterr().out
    assert _state(loaded) == state
    assert len(_alerts(environment, "boreal")) == 1


def test_evaluation_resumes_after_a_mongo_failure(
    loaded: psycopg.Connection, environment: AlertsAdmin
) -> None:
    add_days(loaded, DAY_1, [INCIDENT])
    unreachable = AlertsAdmin("mongodb://127.0.0.1:1/", prefix="pulse_test", timeout_ms=300)

    with pytest.raises(AlertsUnavailableError):
        evaluate_pending(loaded, unreachable)
    unreachable.close()

    assert _marks(loaded)[-1][2] is True
    assert evaluate_pending(loaded, environment) == 1
    assert _marks(loaded)[-1][2] is False


def test_the_command_says_how_to_resume(
    loaded: psycopg.Connection,
    environment: AlertsAdmin,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    def unavailable(*args: object) -> int:
        raise AlertsUnavailableError("MongoDB is unreachable or refused the operation.")

    with monkeypatch.context() as patch:
        patch.setattr(AlertsAdmin, "save_alerts", unavailable)
        assert main(ADVANCE) == 1

    assert "Run the same command again once MongoDB is back." in capsys.readouterr().err
    assert main(ADVANCE) == 0
    assert len(_alerts(environment, "boreal")) == 1


def test_an_inactive_rule_raises_nothing(
    loaded: psycopg.Connection, environment: AlertsAdmin
) -> None:
    loaded.execute("update app.alert_rule set active = false where org_id = 'boreal'")
    add_days(loaded, DAY_1, [INCIDENT])

    assert evaluate_pending(loaded, environment) == 0
    assert _alerts(environment, "boreal") == []
    assert _marks(loaded)[-1][2] is False


def test_the_initial_load_is_never_evaluated(
    loaded: psycopg.Connection, environment: AlertsAdmin
) -> None:
    assert [mark[2] for mark in _marks(loaded)] == [False]
    assert evaluate_pending(loaded, environment) == 0


def test_an_alert_is_never_written_to_another_organisation(environment: AlertsAdmin) -> None:
    alert = Alert("r1", "boreal", "azur", "Azur", 25, DAY_1, 600, 1000, 0.4)

    with pytest.raises(ValueError):
        environment.save_alerts("sextant", [alert])

    assert _alerts(environment, "sextant") == []


# `int()` accepts all of these as 40; a command that changes data takes plain digits only.
@pytest.mark.parametrize("percent", ["4_0", "+40", " 40", "40 ", "\u0664\u0660"])
def test_an_incident_percentage_is_written_in_plain_digits(percent: str) -> None:
    with pytest.raises(AdvanceError):
        parse_incident(f"azur:2026-12-01:{percent}")


# Each of these is refused; loading five weeks takes a second, so they share one load.
_REFUSED_INCIDENTS = (
    ["nochannel:2026-12-01:40"],
    ["azur:2026-12-01:0"],
    ["azur:2026-12-01:100"],
    ["azur-40"],
    ["azur:2026-13-01:40"],
    ["azur:2026-11-30:40"],
    ["azur:2026-12-05:40"],
    ["azur:2026-12-01:40", "azur:2026-12-01:30"],
)


def test_a_bad_incident_changes_nothing(
    loaded: psycopg.Connection,
    environment: AlertsAdmin,
    capsys: pytest.CaptureFixture[str],
) -> None:
    before = _state(loaded)

    for incidents in _REFUSED_INCIDENTS:
        options = [part for incident in incidents for part in ("--incident", incident)]

        assert main(["advance", "--to", "2026-12-01", *options]) == 2, incidents

        assert capsys.readouterr().err, incidents
        assert _state(loaded) == before, incidents


def test_the_same_incident_given_twice_counts_once(loaded: psycopg.Connection) -> None:
    assert add_days(loaded, DAY_1, [INCIDENT, INCIDENT]) == 1


def test_a_different_incident_on_a_loaded_day_is_refused(
    loaded: psycopg.Connection, environment: AlertsAdmin
) -> None:
    assert main(ADVANCE) == 0
    state = _state(loaded)

    assert main(["advance", "--to", "2026-12-01", "--incident", "azur:2026-12-01:30"]) == 2
    assert main(ADVANCE) == 0
    assert _state(loaded) == state


def test_a_far_target_date_is_refused(loaded: psycopg.Connection, environment: AlertsAdmin) -> None:
    before = _state(loaded)

    assert main(["advance", "--to", "2062-01-01"]) == 2

    assert _state(loaded) == before


def test_one_run_adds_at_most_the_limit(
    loaded: psycopg.Connection, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert MAX_DAYS_PER_RUN == 366
    monkeypatch.setattr(advance_module, "MAX_DAYS_PER_RUN", 2)

    with pytest.raises(AdvanceError):
        add_days(loaded, END + timedelta(days=3))
    assert add_days(loaded, END + timedelta(days=2)) == 2


def test_advance_needs_data_and_mongo_settings(
    owner_conn: psycopg.Connection,
    environment: AlertsAdmin,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert main(["advance", "--to", "2026-12-01"]) == 2
    assert "load" in capsys.readouterr().err

    load(owner_conn, end=END, days=1)
    before = _state(owner_conn)
    monkeypatch.delenv("MONGO_ADMIN_URL")
    assert main(["advance", "--to", "2026-12-01"]) == 2
    assert "MONGO_ADMIN_URL" in capsys.readouterr().err
    assert _state(owner_conn) == before

    monkeypatch.delenv("DATABASE_URL")
    assert main(["advance", "--to", "2026-12-01"]) == 2
    assert "DATABASE_URL" in capsys.readouterr().err


def test_reset_refuses_without_mongo_and_changes_nothing(
    loaded: psycopg.Connection,
    environment: AlertsAdmin,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    add_days(loaded, DAY_1, [INCIDENT])
    before = _state(loaded)

    def unreachable(*args: object) -> None:
        raise AlertsUnavailableError("MongoDB is unreachable or refused the operation.")

    with monkeypatch.context() as patch:
        patch.setattr(AlertsAdmin, "ping", unreachable)
        assert main(RESET) == 1
    assert "Nothing was changed." in capsys.readouterr().err
    monkeypatch.delenv("MONGO_ADMIN_URL")
    assert main(RESET) == 2
    assert "MONGO_ADMIN_URL" in capsys.readouterr().err

    assert _state(loaded) == before


def test_reset_clears_alerts_incidents_and_marks_but_keeps_rules_and_journal(
    loaded: psycopg.Connection, environment: AlertsAdmin
) -> None:
    assert main(ADVANCE) == 0
    environment.database("boreal")[JOURNAL].insert_one({"action": "created"})

    assert main(RESET) == 0

    assert _alerts(environment, "boreal") == []
    assert _state(loaded)[3] == 0
    assert [mark[2] for mark in _marks(loaded)] == [False]
    assert loaded.execute("select count(*) from app.alert_rule").fetchone() == (2,)
    assert environment.database("boreal")[JOURNAL].count_documents({}) == 1


def test_a_reset_that_cannot_clear_the_alerts_says_to_run_it_again(
    loaded: psycopg.Connection,
    environment: AlertsAdmin,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert main(ADVANCE) == 0

    def unavailable(*args: object) -> None:
        raise AlertsUnavailableError("MongoDB is unreachable or refused the operation.")

    with monkeypatch.context() as patch:
        patch.setattr(AlertsAdmin, "clear_alerts", unavailable)
        assert main(RESET) == 1

    assert "Run the same command again" in capsys.readouterr().err
    assert main(RESET) == 0
    assert _alerts(environment, "boreal") == []


def test_loading_without_reset_does_not_need_mongo(
    owner_conn: psycopg.Connection,
    test_database_url: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("DATABASE_URL", test_database_url)
    monkeypatch.delenv("MONGO_ADMIN_URL", raising=False)
    arguments = ["load", "--days", "1", "--end", "2026-11-30"]

    assert main(arguments) == 0
    assert main([*arguments, "--if-empty"]) == 0


@pytest.mark.parametrize("arguments", [["load", "--days", "1"], ["advance", "--to", "2026-12-01"]])
@pytest.mark.parametrize(
    "url",
    [
        # A badly escaped password, then a server that does not answer. Both are invented.
        f"postgresql://someone:Abc%zzSecret@{_NOWHERE}",  # pragma: allowlist secret
        f"postgresql://someone:AbcSecret@{_NOWHERE}",  # pragma: allowlist secret
    ],
)
def test_a_connection_failure_never_quotes_the_address(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    arguments: list[str],
    url: str,
) -> None:
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("MONGO_ADMIN_URL", "mongodb://127.0.0.1:1/")

    assert main(arguments) == 1

    error = capsys.readouterr().err
    assert "PostgreSQL" in error
    assert "Secret" not in error
    assert "127.0.0.1" not in error
