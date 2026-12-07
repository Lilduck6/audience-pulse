"""Upgrading an installed 0.1.0 database keeps what it holds."""

from datetime import date

import psycopg
from alembic import command
from alembic.config import Config

from pulse_data.accounts import seed_demo_accounts
from pulse_data.load import load

# The last migration of version 0.1.0.
VERSION_0_1_0 = "0002"
TABLES = (
    "gold.broadcast",
    "gold.audience",
    "gold.daily_channel",
    "app.user_account",
    "app.session",
)


def _counts(conn: psycopg.Connection) -> dict[str, int]:
    """Number of rows of each table that existed in 0.1.0."""
    counts: dict[str, int] = {}
    for table in TABLES:
        row = conn.execute(f"select count(*) from {table}").fetchone()
        assert row is not None
        counts[table] = int(row[0])
    return counts


def test_upgrading_from_0_1_0_keeps_everything(
    owner_conn: psycopg.Connection, test_database_url: str
) -> None:
    config = Config("alembic.ini")
    config.attributes["conninfo"] = test_database_url
    command.downgrade(config, "base")
    try:
        command.upgrade(config, VERSION_0_1_0)
        load(owner_conn, end=date(2026, 11, 30), days=2)
        seed_demo_accounts(owner_conn, "test-password-only")  # pragma: allowlist secret
        owner_conn.execute(
            "insert into app.session (token_hash, user_id, csrf_token, expires_at)"
            " select 'digest', min(user_id), 'csrf', now() + interval '1 hour'"
            " from app.user_account"
        )
        before = _counts(owner_conn)
        assert all(before.values())

        command.upgrade(config, "head")

        assert _counts(owner_conn) == before
        # Days that were already there are never evaluated for alerts.
        row = owner_conn.execute("select bool_or(needs_evaluation) from gold.load_batch").fetchone()
        assert row == (False,)
    finally:
        command.upgrade(config, "head")
