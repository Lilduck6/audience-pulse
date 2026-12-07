"""Alert rules: what the application role can and cannot do with them, enforced by PostgreSQL."""

from datetime import date
from typing import Any

import psycopg
import pytest

from pulse_data.load import load

END = date(2026, 11, 30)
INSERT = "insert into app.alert_rule (org_id, channel_id, drop_percent) values (%s, %s, %s)"


@pytest.fixture
def rules(owner_conn: psycopg.Connection) -> None:
    """One day of data and one rule in each organisation."""
    load(owner_conn, end=END, days=1)
    owner_conn.execute(INSERT, ("boreal", "azur", 25))
    owner_conn.execute(INSERT, ("sextant", "mistral", 25))


def _run(
    conn: psycopg.Connection, org_id: str | None, query: str, parameters: tuple[Any, ...] = ()
) -> psycopg.Cursor:
    """Run one statement in its own transaction, as the given organisation."""
    with conn.transaction():
        if org_id is not None:
            conn.execute("select set_config('app.org_id', %s, true)", (org_id,))
        return conn.execute(query, parameters)


def _channels(conn: psycopg.Connection, org_id: str | None) -> set[str]:
    """The channels of the rules this organisation sees."""
    return {row[0] for row in _run(conn, org_id, "select channel_id from app.alert_rule")}


def _all_rules(owner_conn: psycopg.Connection) -> list[tuple[Any, ...]]:
    """Every rule, as the owner sees them."""
    return owner_conn.execute(
        "select org_id, channel_id, drop_percent, active from app.alert_rule order by org_id"
    ).fetchall()


@pytest.mark.usefixtures("rules")
@pytest.mark.parametrize(
    ("org_id", "channels"),
    [
        ("boreal", {"azur"}),
        ("sextant", {"mistral"}),
        (None, set()),
        ("", set()),
        ("unknown", set()),
    ],
)
def test_app_role_sees_only_its_rules(
    app_conn: psycopg.Connection, org_id: str | None, channels: set[str]
) -> None:
    assert _channels(app_conn, org_id) == channels


@pytest.mark.usefixtures("rules")
@pytest.mark.parametrize(
    "statement",
    [
        "update app.alert_rule set active = false where channel_id = 'mistral'",
        "delete from app.alert_rule where channel_id = 'mistral'",
    ],
)
def test_another_organisations_rule_cannot_be_changed_or_deleted(
    app_conn: psycopg.Connection, owner_conn: psycopg.Connection, statement: str
) -> None:
    assert _run(app_conn, "boreal", statement).rowcount == 0
    assert _all_rules(owner_conn) == [
        ("boreal", "azur", 25, True),
        ("sextant", "mistral", 25, True),
    ]


@pytest.mark.usefixtures("rules")
def test_a_rule_cannot_be_inserted_for_another_organisation(app_conn: psycopg.Connection) -> None:
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        _run(app_conn, "boreal", INSERT, ("sextant", "mistral", 10))


@pytest.mark.usefixtures("rules")
@pytest.mark.parametrize("channel_id", ["mistral", "nowhere"])
def test_a_foreign_channel_is_refused_like_a_missing_one(
    app_conn: psycopg.Connection, channel_id: str
) -> None:
    with pytest.raises(psycopg.errors.ForeignKeyViolation):
        _run(app_conn, "boreal", INSERT, ("boreal", channel_id, 10))


@pytest.mark.usefixtures("rules")
@pytest.mark.parametrize(
    ("column", "value"),
    [("rule_id", "00000000-0000-0000-0000-000000000001"), ("created_at", "2000-01-01")],
)
def test_the_identifier_and_date_of_a_rule_are_not_chosen_by_the_application(
    app_conn: psycopg.Connection, column: str, value: str
) -> None:
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        _run(
            app_conn,
            "boreal",
            f"insert into app.alert_rule (org_id, channel_id, drop_percent, {column})"
            " values ('boreal', 'pixel', 10, %s)",
            (value,),
        )


@pytest.mark.usefixtures("rules")
def test_a_channel_with_rules_cannot_change_owner(owner_conn: psycopg.Connection) -> None:
    """Otherwise its rules would follow it into the other organisation."""
    with pytest.raises(psycopg.errors.ForeignKeyViolation):
        owner_conn.execute("update gold.channel set org_id = 'sextant' where channel_id = 'azur'")


@pytest.mark.usefixtures("rules")
@pytest.mark.parametrize(
    "column", ["drop_percent = 1", "org_id = 'boreal'", "channel_id = 'pixel'"]
)
def test_only_the_active_flag_can_be_updated(app_conn: psycopg.Connection, column: str) -> None:
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        _run(app_conn, "boreal", f"update app.alert_rule set {column}")


@pytest.mark.usefixtures("rules")
def test_the_same_rule_cannot_exist_twice(app_conn: psycopg.Connection) -> None:
    with pytest.raises(psycopg.errors.UniqueViolation):
        _run(app_conn, "boreal", INSERT, ("boreal", "azur", 25))


@pytest.mark.usefixtures("rules")
@pytest.mark.parametrize("drop_percent", [0, 91])
def test_threshold_must_be_between_1_and_90(
    app_conn: psycopg.Connection, drop_percent: int
) -> None:
    with pytest.raises(psycopg.errors.CheckViolation):
        _run(app_conn, "boreal", INSERT, ("boreal", "pixel", drop_percent))
