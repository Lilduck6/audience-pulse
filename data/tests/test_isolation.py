"""What the application role can and cannot see, enforced by PostgreSQL itself."""

import os
from datetime import date
from typing import Any

import psycopg
import pytest
from alembic import command
from alembic.config import Config

from pulse_data.load import load

END = date(2026, 11, 30)
PROTECTED = ("gold.organisation", "gold.channel", "gold.daily_channel")


@pytest.fixture
def loaded(owner_conn: psycopg.Connection) -> None:
    load(owner_conn, end=END, days=2)


def _values(conn: psycopg.Connection, query: str, org_id: str | None) -> set[str]:
    """Run a query inside one transaction, as the given organisation."""
    with conn.transaction():
        if org_id is not None:
            conn.execute("select set_config('app.org_id', %s, true)", (org_id,))
        return {row[0] for row in conn.execute(query).fetchall()}


@pytest.mark.usefixtures("loaded")
@pytest.mark.parametrize(
    ("org_id", "channels"),
    [("boreal", {"azur", "horizon", "pixel"}), ("sextant", {"agora", "lumen", "mistral"})],
)
def test_app_role_sees_only_its_organisation(
    app_conn: psycopg.Connection, org_id: str, channels: set[str]
) -> None:
    assert _values(app_conn, "select channel_id from gold.channel", org_id) == channels
    assert _values(app_conn, "select channel_id from gold.daily_channel", org_id) == channels
    assert _values(app_conn, "select org_id from gold.organisation", org_id) == {org_id}


@pytest.mark.usefixtures("loaded")
@pytest.mark.parametrize("table", PROTECTED)
@pytest.mark.parametrize("org_id", [None, "", "unknown"])
def test_app_role_without_a_valid_organisation_sees_nothing(
    app_conn: psycopg.Connection, table: str, org_id: str | None
) -> None:
    assert _values(app_conn, f"select 1::text from {table}", org_id) == set()


@pytest.mark.usefixtures("loaded")
def test_unowned_channels_are_invisible_to_every_organisation(
    app_conn: psycopg.Connection,
) -> None:
    for org_id in ("boreal", "sextant"):
        seen = _values(app_conn, "select channel_id from gold.daily_channel", org_id)
        assert not seen & {"stade", "cadence"}


@pytest.mark.usefixtures("loaded")
def test_organisation_setting_does_not_outlive_the_transaction(
    app_conn: psycopg.Connection,
) -> None:
    assert _values(app_conn, "select channel_id from gold.channel", "boreal")
    assert _values(app_conn, "select channel_id from gold.channel", None) == set()


@pytest.mark.usefixtures("loaded")
def test_market_total_and_load_dates_are_shared(app_conn: psycopg.Connection) -> None:
    assert len(_values(app_conn, "select air_date::text from gold.daily_market", "boreal")) == 2
    assert _values(app_conn, "select last_date::text from gold.load_batch", "boreal")


@pytest.mark.usefixtures("loaded")
@pytest.mark.parametrize(
    "statement",
    [
        "delete from gold.daily_channel",
        "update gold.channel set org_id = 'boreal'",
        "insert into gold.organisation values ('intruder', 'x')",
        "truncate gold.daily_market",
        "select * from gold.audience",
        "select * from gold.broadcast",
        "select * from gold.programme",
        "select * from gold.simulated_incident",
        "create table gold.mine (x int)",
        "create table public.mine (x int)",
        "set role pulse_owner",
    ],
)
def test_app_role_cannot_write_read_detail_or_escalate(
    app_conn: psycopg.Connection, statement: str
) -> None:
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        with app_conn.transaction():
            app_conn.execute("select set_config('app.org_id', 'boreal', true)")
            app_conn.execute(statement)


def test_app_role_has_no_special_power(owner_conn: psycopg.Connection) -> None:
    row = owner_conn.execute(
        "select rolsuper, rolbypassrls, rolcreatedb, rolcreaterole, rolreplication"
        " from pg_roles where rolname = 'pulse_app'"
    ).fetchone()
    assert row == (False, False, False, False, False)
    owned = owner_conn.execute(
        "select relname from pg_class where relowner = 'pulse_app'::regrole"
    ).fetchall()
    assert owned == []


def test_migration_refuses_a_missing_application_password(
    owner_conn: psycopg.Connection, test_database_url: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    config = Config("alembic.ini")
    config.attributes["conninfo"] = test_database_url
    command.downgrade(config, "base")
    monkeypatch.delenv("PULSE_APP_PASSWORD")
    try:
        with pytest.raises(RuntimeError, match="PULSE_APP_PASSWORD"):
            command.upgrade(config, "head")
    finally:
        monkeypatch.undo()
        command.upgrade(config, "head")


def test_app_role_privileges_are_exactly_these(owner_conn: psycopg.Connection) -> None:
    """A new grant, or a readable table without row-level security, must be a deliberate change."""
    privileges = owner_conn.execute(
        """
        select c.relname, p.privilege, c.relrowsecurity
        from pg_class c
        join pg_namespace n on n.oid = c.relnamespace
        cross join unnest(array['SELECT','INSERT','UPDATE','DELETE','TRUNCATE','REFERENCES',
                                'TRIGGER']) as p(privilege)
        where n.nspname = 'gold' and c.relkind in ('r', 'v', 'm', 'p')
              and has_table_privilege('pulse_app', c.oid, p.privilege)
        order by 1, 2
        """
    ).fetchall()
    assert privileges == [
        ("channel", "SELECT", True),
        ("daily_channel", "SELECT", True),
        ("daily_market", "SELECT", False),
        ("load_batch", "SELECT", False),
        ("organisation", "SELECT", True),
    ]


def test_app_role_belongs_to_no_other_role(owner_conn: psycopg.Connection) -> None:
    memberships = owner_conn.execute(
        "select roleid::regrole::text from pg_auth_members where member = 'pulse_app'::regrole"
    ).fetchall()
    assert memberships == []


def test_migration_never_sends_the_password_in_clear(
    owner_conn: psycopg.Connection, test_database_url: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Statements can end up in server logs."""
    sent: list[str] = []
    execute = psycopg.Cursor.execute

    def record(cursor: Any, query: Any, *args: Any, **kwargs: Any) -> Any:
        sent.append(str(query))
        return execute(cursor, query, *args, **kwargs)

    config = Config("alembic.ini")
    config.attributes["conninfo"] = test_database_url
    command.downgrade(config, "base")
    monkeypatch.setattr(psycopg.Cursor, "execute", record)
    command.upgrade(config, "head")

    password = os.environ["PULSE_APP_PASSWORD"]
    assert not [query for query in sent if password in query]
    assert any("SCRAM-SHA-256$" in query for query in sent)


def test_app_role_privileges_on_application_tables_are_exactly_these(
    owner_conn: psycopg.Connection,
) -> None:
    privileges = owner_conn.execute(
        """
        select c.relname, p.privilege
        from pg_class c
        join pg_namespace n on n.oid = c.relnamespace
        cross join unnest(array['SELECT','INSERT','UPDATE','DELETE','TRUNCATE','REFERENCES',
                                'TRIGGER']) as p(privilege)
        where n.nspname = 'app' and c.relkind in ('r', 'v', 'm', 'p')
              and has_table_privilege('pulse_app', c.oid, p.privilege)
        order by 1, 2
        """
    ).fetchall()
    assert privileges == [
        ("alert_rule", "DELETE"),
        ("alert_rule", "SELECT"),
        ("login_failure", "DELETE"),
        ("login_failure", "INSERT"),
        ("login_failure", "SELECT"),
        ("session", "DELETE"),
        ("session", "INSERT"),
        ("session", "SELECT"),
        ("user_account", "SELECT"),
    ]


def test_app_role_column_privileges_are_exactly_these(owner_conn: psycopg.Connection) -> None:
    """A grant on a column does not show as a table privilege: every such grant is listed here."""
    privileges = owner_conn.execute(
        """
        select n.nspname || '.' || c.relname, a.attname, p.privilege
        from pg_class c
        join pg_namespace n on n.oid = c.relnamespace
        join pg_attribute a on a.attrelid = c.oid and a.attnum > 0 and not a.attisdropped
        cross join unnest(array['SELECT','INSERT','UPDATE','REFERENCES']) as p(privilege)
        where n.nspname in ('gold', 'app') and c.relkind in ('r', 'v', 'm', 'p')
              and has_column_privilege('pulse_app', c.oid, a.attnum, p.privilege)
              and not has_table_privilege('pulse_app', c.oid, p.privilege)
        order by 1, 2, 3
        """
    ).fetchall()
    assert privileges == [
        ("app.alert_rule", "active", "UPDATE"),
        ("app.alert_rule", "channel_id", "INSERT"),
        ("app.alert_rule", "drop_percent", "INSERT"),
        ("app.alert_rule", "org_id", "INSERT"),
    ]
