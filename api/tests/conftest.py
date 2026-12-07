"""An application connected to the test database, with the demonstration accounts."""

from collections.abc import Iterator

import psycopg
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from pulse_api.config import Settings
from pulse_api.main import create_app
from pulse_data.accounts import seed_demo_accounts
from pulse_data.tenants import ORGANISATIONS

PASSWORD = "test-password-only"  # pragma: allowlist secret


@pytest.fixture
def accounts(owner_conn: psycopg.Connection) -> None:
    """Both organisations and their two accounts each."""
    for organisation in ORGANISATIONS:
        owner_conn.execute(
            "insert into gold.organisation (org_id, name) values (%s, %s)",
            (organisation.org_id, organisation.name),
        )
    seed_demo_accounts(owner_conn, PASSWORD)


@pytest.fixture
def app(app_url: str, accounts: None) -> FastAPI:
    """The application using the restricted role, over plain HTTP."""
    return create_app(Settings(database_url=app_url, cookie_secure=False))


@pytest.fixture
def client(app: FastAPI) -> Iterator[TestClient]:
    """A browser-like client that keeps cookies."""
    with TestClient(app) as test_client:
        yield test_client
