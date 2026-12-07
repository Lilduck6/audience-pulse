"""Shared test fixtures: a throwaway PostgreSQL database, migrated once and emptied per test."""

import os
from collections.abc import Iterator, Mapping

import psycopg
import pytest
from alembic import command
from alembic.config import Config
from psycopg.conninfo import conninfo_to_dict, make_conninfo

# Local-only defaults matching docker-compose.yml; CI provides its own values.
OWNER_URL = os.environ.get(
    "DATABASE_URL",
    "postgresql://pulse_owner:pulse_local_dev_only"  # pragma: allowlist secret
    "@127.0.0.1:5432/pulse",
)
TEST_DATABASE = "pulse_test"
LOCAL_APP_PASSWORD = "pulse_app_local_dev_only"  # pragma: allowlist secret


def app_password_for(conninfo: str, environ: Mapping[str, str]) -> str:
    """Choose the application role's password for tests, or refuse to run.

    The tests set this password on the whole server, so they only run against a local
    server, or a throwaway CI database that brings its own password.
    """
    host = str(conninfo_to_dict(conninfo).get("host") or environ.get("PGHOST", ""))
    password = environ.get("PULSE_APP_PASSWORD")
    if host.strip("[]") in {"", "localhost", "127.0.0.1", "::1"}:
        return password or LOCAL_APP_PASSWORD
    if environ.get("CI") == "true" and host == "db" and password:
        return password
    raise RuntimeError(f"Refusing to run the tests: database host {host!r} is not local")


@pytest.fixture(scope="session")
def test_database_url() -> str:
    """Create the test database from scratch and migrate it."""
    # Checked before anything is dropped or changed on the server.
    os.environ["PULSE_APP_PASSWORD"] = app_password_for(OWNER_URL, os.environ)
    try:
        with psycopg.connect(OWNER_URL, autocommit=True, connect_timeout=5) as conn:
            conn.execute(f"drop database if exists {TEST_DATABASE} with (force)")
            conn.execute(f"create database {TEST_DATABASE}")
    except psycopg.OperationalError as error:
        pytest.fail(f"No database. Start it with: docker compose up -d db\n{error}")
    url = make_conninfo(OWNER_URL, dbname=TEST_DATABASE)
    config = Config("alembic.ini")
    config.attributes["conninfo"] = url
    command.upgrade(config, "head")
    return url


@pytest.fixture
def owner_conn(test_database_url: str) -> Iterator[psycopg.Connection]:
    """Owner connection to an empty, migrated database."""
    with psycopg.connect(test_database_url, autocommit=True) as conn:
        tables = conn.execute(
            "select format('%I.%I', schemaname, tablename) from pg_tables"
            " where schemaname in ('gold', 'app')"
        ).fetchall()
        if tables:
            conn.execute(f"truncate {', '.join(row[0] for row in tables)} restart identity cascade")
        yield conn


@pytest.fixture
def app_url(test_database_url: str) -> str:
    """Connection string of the restricted application role."""
    return make_conninfo(
        test_database_url, user="pulse_app", password=os.environ["PULSE_APP_PASSWORD"]
    )


@pytest.fixture
def app_conn(app_url: str, owner_conn: psycopg.Connection) -> Iterator[psycopg.Connection]:
    """Application connection; depends on owner_conn so the tables are emptied first."""
    with psycopg.connect(app_url, autocommit=True) as conn:
        yield conn
