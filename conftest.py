"""Shared test fixtures: throwaway PostgreSQL and MongoDB databases, emptied per test."""

import os
from collections.abc import Iterator

import psycopg
import pytest
from alembic import command
from alembic.config import Config
from infra.database_guard import app_password_for, check_mongo_members, check_mongo_server
from infra.mongo_cleanup import remove_test_data
from psycopg.conninfo import make_conninfo
from pymongo.uri_parser import parse_uri

from pulse_data.mongo import ALERTS, API_USER, JOURNAL, AlertsAdmin, AlertsUnavailableError

# Local-only defaults matching docker-compose.yml; CI provides its own values.
OWNER_URL = os.environ.get(
    "DATABASE_URL",
    "postgresql://pulse_owner:pulse_local_dev_only"  # pragma: allowlist secret
    "@127.0.0.1:5432/pulse",
)
TEST_DATABASE = "pulse_test"
# Local-only default matching docker-compose.yml; CI provides its own value.
MONGO_ADMIN_URL = os.environ.get(
    "MONGO_ADMIN_URL",
    "mongodb://pulse_admin:pulse_mongo_local_dev_only"  # pragma: allowlist secret
    "@127.0.0.1:27017/?authSource=admin",
)
# The two real organisations, and the two invented by the API tests.
TEST_ORGANISATIONS = ("boreal", "sextant", "o1", "o2")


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


@pytest.fixture(scope="session")
def mongo_admin_url() -> str:
    """Administrator address of the test MongoDB server, checked to be a throwaway one."""
    check_mongo_server(MONGO_ADMIN_URL, os.environ)
    return MONGO_ADMIN_URL


@pytest.fixture(scope="session")
def mongo_passwords() -> dict[str, str]:
    """Password of each organisation's account in the test databases."""
    return {org_id: f"{org_id}-test-only-passphrase" for org_id in TEST_ORGANISATIONS}


@pytest.fixture(scope="session")
def alerts_admin(mongo_admin_url: str, mongo_passwords: dict[str, str]) -> Iterator[AlertsAdmin]:
    """Prepare the `pulse_test_*` databases and accounts from scratch."""
    admin = AlertsAdmin(mongo_admin_url, prefix=TEST_DATABASE, timeout_ms=5_000)
    try:
        admin.ping()
    except AlertsUnavailableError as error:
        pytest.fail(f"No MongoDB. Start it with: docker compose up -d mongo\n{error}")
    # Before anything is deleted: the server must not lead the driver elsewhere.
    check_mongo_members(mongo_admin_url, os.environ)
    try:
        remove_test_data(admin, TEST_ORGANISATIONS)
        admin.setup(mongo_passwords)
        yield admin
    finally:
        # No test account stays on the server between two runs, even if the preparation failed.
        remove_test_data(admin, TEST_ORGANISATIONS)
        admin.close()


@pytest.fixture
def mongo_clean(alerts_admin: AlertsAdmin) -> AlertsAdmin:
    """The test databases with no document left; accounts and indexes stay."""
    for org_id in TEST_ORGANISATIONS:
        for collection in (ALERTS, JOURNAL):
            alerts_admin.database(org_id)[collection].delete_many({})
    return alerts_admin


@pytest.fixture
def mongo_urls(
    alerts_admin: AlertsAdmin, mongo_admin_url: str, mongo_passwords: dict[str, str]
) -> dict[str, str]:
    """Address of the application account, by organisation."""
    [(host, port)] = parse_uri(mongo_admin_url)["nodelist"]
    server = f"[{host}]:{port}" if ":" in host else f"{host}:{port}"
    # The database in the path is the one used, and the one that holds the account.
    return {
        org_id: f"mongodb://{API_USER}:{password}@{server}/{alerts_admin.database(org_id).name}"
        for org_id, password in mongo_passwords.items()
    }
