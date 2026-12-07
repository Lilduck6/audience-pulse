"""An application connected to the test database, with the demonstration accounts."""

from collections.abc import Iterator
from datetime import date

import psycopg
import pytest
from argon2 import PasswordHasher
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


# Minutes viewed on 2026-11-01 then 2026-11-02. Round figures, so results can be checked by hand:
# 1 440 000 minutes in a day is an average audience of 1 000.
_LIVE = {
    "alpha": ("o1", 1_440_000, 2_880_000),
    "delta": ("o1", 1_440_000, 1_440_000),
    "beta": ("o2", 2_880_000, 1_440_000),
    "gamma": (None, 1_440_000, 1_440_000),
}
_REPLAY = {"alpha": 600_000}


@pytest.fixture
def dataset(owner_conn: psycopg.Connection) -> None:
    """Two small organisations, one channel of nobody, two days, one account per organisation."""
    password_hash = PasswordHasher().hash(PASSWORD)
    for org_id in ("o1", "o2"):
        owner_conn.execute(
            "insert into gold.organisation (org_id, name) values (%s, %s)", (org_id, org_id)
        )
        owner_conn.execute(
            "insert into app.user_account (org_id, email, password_hash, role)"
            " values (%s, %s, %s, 'admin')",
            (org_id, f"admin@{org_id}.example", password_hash),
        )
    days = (date(2026, 11, 1), date(2026, 11, 2))
    for order, (channel_id, (owner, *live)) in enumerate(_LIVE.items()):
        owner_conn.execute(
            "insert into gold.channel (channel_id, name, sort_order, org_id)"
            " values (%s, %s, %s, %s)",
            (channel_id, channel_id.title(), order, owner),
        )
        for day, minutes in zip(days, live, strict=True):
            owner_conn.execute(
                "insert into gold.daily_channel"
                " (air_date, channel_id, org_id, live_minutes, replay_minutes)"
                " values (%s, %s, %s, %s, %s)",
                (day, channel_id, owner, minutes, _REPLAY.get(channel_id, 0)),
            )
    owner_conn.execute(
        "insert into gold.daily_market (air_date, live_minutes)"
        " select air_date, sum(live_minutes) from gold.daily_channel group by air_date"
    )
    owner_conn.execute("insert into gold.load_batch (first_date, last_date) values (%s, %s)", days)


@pytest.fixture
def data_app(app_url: str, dataset: None) -> FastAPI:
    """The application over the small data set, with a single pooled connection."""
    return create_app(Settings(database_url=app_url, cookie_secure=False, pool_max_size=1))


def _sign_in(client: TestClient, org_id: str) -> TestClient:
    """Open a session for the account of one organisation."""
    response = client.post(
        "/api/v1/auth/login", json={"email": f"admin@{org_id}.example", "password": PASSWORD}
    )
    assert response.status_code == 200
    return client


@pytest.fixture
def client_o1(data_app: FastAPI) -> Iterator[TestClient]:
    """Signed in as organisation o1; this client also opens and closes the application."""
    with TestClient(data_app) as test_client:
        yield _sign_in(test_client, "o1")


@pytest.fixture
def client_o2(data_app: FastAPI, client_o1: TestClient) -> TestClient:
    """Signed in as organisation o2, on the same running application."""
    return _sign_in(TestClient(data_app), "o2")
