"""Signing in, staying signed in and signing out."""

import hashlib
import logging
from concurrent.futures import ThreadPoolExecutor
from typing import Any

import psycopg
import pytest
from conftest import PASSWORD
from fastapi import FastAPI
from fastapi.testclient import TestClient

from pulse_api.config import Settings
from pulse_api.db import Database
from pulse_api.main import create_app
from pulse_data.accounts import seed_demo_accounts

ADMIN = "admin@boreal.example"
LOGIN = "/api/v1/auth/login"
ME = "/api/v1/auth/me"
LOGOUT = "/api/v1/auth/logout"
# Invented values, used only to be refused.
WRONG = "wrong-password"  # pragma: allowlist secret
CANARY = "secret-value"  # pragma: allowlist secret


def _login(client: TestClient, email: str = ADMIN, password: str = PASSWORD) -> Any:
    return client.post(LOGIN, json={"email": email, "password": password})


def test_health_needs_no_session(client: TestClient) -> None:
    assert client.get("/api/v1/health").json() == {"status": "ok"}


def test_login_sets_http_only_cookie_and_returns_identity(client: TestClient) -> None:
    response = _login(client)

    assert response.status_code == 200
    body = response.json()
    assert body.pop("csrf_token")
    assert body == {
        "email": ADMIN,
        "role": "admin",
        "organisation": {"id": "boreal", "name": "Groupe Boréal"},
    }
    cookie = response.headers["set-cookie"].lower()
    assert cookie.startswith("pulse_session=")
    assert "httponly" in cookie and "samesite=lax" in cookie and "path=/" in cookie
    assert "secure" not in cookie
    me = client.get(ME)
    assert me.status_code == 200 and me.json() == response.json()


def test_secure_cookie_is_bound_to_this_host(app_url: str, accounts: None) -> None:
    app = create_app(Settings(database_url=app_url))
    with TestClient(app, base_url="https://testserver") as client:
        response = _login(client)
        cookie = response.headers["set-cookie"].lower()
        assert cookie.startswith("__host-pulse_session=")
        assert "secure" in cookie and "path=/" in cookie and "domain" not in cookie
        assert client.get(ME).status_code == 200
        token = response.json()["csrf_token"]
        assert client.post(LOGOUT, headers={"X-CSRF-Token": token}).status_code == 204
        assert client.get(ME).status_code == 401


def test_each_organisation_gets_its_own_identity(client: TestClient) -> None:
    body = _login(client, "analyst@sextant.example").json()
    assert (body["organisation"]["id"], body["role"]) == ("sextant", "analyst")


def test_email_is_trimmed_and_case_insensitive(client: TestClient) -> None:
    assert _login(client, "  Admin@Boreal.example ").status_code == 200


def test_wrong_password_and_unknown_email_look_identical(client: TestClient) -> None:
    wrong = _login(client, password="not-the-password")
    unknown = _login(client, "nobody@boreal.example")

    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json() == {"detail": "invalid_credentials"}
    assert "set-cookie" not in wrong.headers


def test_sixth_attempt_in_15_minutes_is_429(client: TestClient, app: FastAPI) -> None:
    for _ in range(5):
        assert _login(client, password=WRONG).status_code == 401

    blocked = _login(client)

    assert blocked.status_code == 429
    assert blocked.json() == {"detail": "too_many_attempts"}
    with TestClient(app, client=("203.0.113.9", 4000)) as elsewhere:
        assert _login(elsewhere).status_code == 200


def test_failures_older_than_15_minutes_no_longer_count(
    client: TestClient, owner_conn: psycopg.Connection
) -> None:
    for _ in range(5):
        _login(client, password=WRONG)
    owner_conn.execute("update app.login_failure set failed_at = now() - interval '16 minutes'")

    assert _login(client).status_code == 200


def test_a_successful_login_resets_the_count(client: TestClient) -> None:
    for _ in range(4):
        _login(client, password=WRONG)
    assert _login(client).status_code == 200

    for _ in range(5):
        assert _login(client, password=WRONG).status_code == 401


def test_parallel_guesses_cannot_exceed_the_limit(client: TestClient) -> None:
    with ThreadPoolExecutor(max_workers=10) as pool:
        statuses = list(
            pool.map(lambda i: _login(client, password=f"guess-{i}").status_code, range(20))
        )

    assert statuses.count(401) <= 5
    assert statuses.count(401) + statuses.count(429) == 20


@pytest.mark.parametrize("cookie", [None, "forged", "", "x" * 5000])
def test_me_without_cookie_or_with_forged_cookie_is_401(
    client: TestClient, cookie: str | None
) -> None:
    if cookie is not None:
        client.cookies.set("pulse_session", cookie)

    response = client.get(ME)

    assert response.status_code == 401
    assert response.json() == {"detail": "not_authenticated"}


def test_expired_session_is_401(client: TestClient, owner_conn: psycopg.Connection) -> None:
    _login(client)
    owner_conn.execute("update app.session set expires_at = now() - interval '1 second'")

    assert client.get(ME).status_code == 401


def test_session_lasts_eight_hours(client: TestClient, owner_conn: psycopg.Connection) -> None:
    _login(client)

    row = owner_conn.execute(
        "select expires_at between now() + interval '7 hours 59 minutes'"
        " and now() + interval '8 hours' from app.session"
    ).fetchone()
    assert row == (True,)


def test_logout_requires_csrf_then_invalidates_the_cookie(client: TestClient) -> None:
    token = _login(client).json()["csrf_token"]
    session = client.cookies["pulse_session"]

    refused = client.post(LOGOUT)
    wrong = client.post(LOGOUT, headers={"X-CSRF-Token": "wrong"})
    odd = client.post(LOGOUT, headers={b"X-CSRF-Token": "é".encode("latin-1")})
    assert [r.status_code for r in (refused, wrong, odd)] == [403, 403, 403]
    assert refused.json() == {"detail": "bad_csrf"}
    assert client.get(ME).status_code == 200

    done = client.post(LOGOUT, headers={"X-CSRF-Token": token})

    assert done.status_code == 204
    assert 'pulse_session=""' in done.headers["set-cookie"]
    client.cookies.set("pulse_session", session)
    assert client.get(ME).status_code == 401


def test_logout_without_session_is_401(client: TestClient) -> None:
    assert client.post(LOGOUT).status_code == 401


def test_login_refuses_a_body_a_cross_site_form_could_send(client: TestClient) -> None:
    body = f'{{"email": "{ADMIN}", "password": "{PASSWORD}"}}'

    response = client.post(LOGIN, content=body, headers={"Content-Type": "text/plain"})

    assert response.status_code == 422
    assert "set-cookie" not in response.headers


@pytest.mark.parametrize(
    "body",
    [
        {"email": ADMIN, "password": CANARY * 40},
        {"email": "a\u0000@boreal.example", "password": CANARY},
        {"email": "a" * 300, "password": CANARY},
        {"email": ADMIN, "password": ""},
        {"password": CANARY},
    ],
)
def test_invalid_login_body_is_422_and_does_not_echo_the_password(
    client: TestClient, body: dict[str, str]
) -> None:
    response = client.post(LOGIN, json=body)

    assert response.status_code == 422
    assert CANARY not in response.text


def test_database_stores_neither_password_nor_session_token_in_clear(
    client: TestClient, owner_conn: psycopg.Connection
) -> None:
    _login(client)
    token = client.cookies["pulse_session"]

    hashes = owner_conn.execute("select password_hash from app.user_account").fetchall()
    assert len(hashes) == 4 and all(row[0].startswith("$argon2id$") for row in hashes)
    stored = owner_conn.execute("select token_hash from app.session").fetchone()
    assert stored == (hashlib.sha256(token.encode()).hexdigest(),)


def test_responses_are_not_cached(client: TestClient) -> None:
    assert _login(client).headers["cache-control"] == "no-store"
    assert client.get(ME).headers["cache-control"] == "no-store"


def test_request_log_has_no_password_or_session(
    client: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.INFO, logger="pulse_api"):
        csrf = _login(client).json()["csrf_token"]
        client.get(ME)

    lines = [r.getMessage() for r in caplog.records if r.name.startswith("pulse_api")]
    assert any('"path": "/api/v1/auth/login"' in line and '"status": 200' in line for line in lines)
    text = "\n".join(lines)
    for secret in (PASSWORD, csrf, client.cookies["pulse_session"]):
        assert secret not in text


def test_database_down_is_503_without_details() -> None:
    url = "postgresql://x:secret-value@127.0.0.1:1/none"  # pragma: allowlist secret
    with TestClient(create_app(Settings(database_url=url, cookie_secure=False))) as client:
        response = _login(client)

    assert response.status_code == 503
    assert response.json() == {"detail": "data_unavailable"}


def test_printing_the_settings_never_shows_a_password() -> None:
    environ = {
        "API_DATABASE_URL": "postgresql://app:db-canary@db/pulse",  # pragma: allowlist secret
        "API_MONGO_URL_O1": "mongodb://api:mongo-canary@mongo/pulse_o1",  # pragma: allowlist secret
    }

    shown = repr(Settings.from_env(environ))

    assert "canary" not in shown


def test_settings_from_environment() -> None:
    url = "postgresql://localhost/pulse"
    defaults = Settings.from_env({"API_DATABASE_URL": url})
    assert (defaults.database_url, defaults.cookie_secure, defaults.session_hours) == (url, True, 8)
    for value in ("no", "0", "False ", ""):
        env = {"API_DATABASE_URL": url, "PULSE_COOKIE_SECURE": value}
        assert Settings.from_env(env).cookie_secure is True
    env = {"API_DATABASE_URL": url, "PULSE_COOKIE_SECURE": "false"}
    assert Settings.from_env(env).cookie_secure is False
    with pytest.raises(RuntimeError, match="API_DATABASE_URL"):
        Settings.from_env({})


def test_signing_in_again_ends_the_previous_session(client: TestClient) -> None:
    _login(client)
    first = client.cookies["pulse_session"]
    _login(client)

    client.cookies.clear()
    client.cookies.set("pulse_session", first)

    assert client.get(ME).status_code == 401


def test_a_page_holding_another_session_s_token_reads_nothing(
    client: TestClient, app: FastAPI
) -> None:
    old = _login(client).json()["csrf_token"]
    # The same browser signs in as someone else: the cookie changes, the open page does not know.
    new = _login(client, "admin@sextant.example").json()["csrf_token"]
    # Every reading route, so that a route added later is covered too.
    readings = [
        path
        for path, operations in app.openapi()["paths"].items()
        if "get" in operations and path not in (ME, "/api/v1/health")
    ]
    assert len(readings) >= 5

    for path in readings:
        refused = client.get(path, headers={"X-CSRF-Token": old})
        assert (refused.status_code, refused.json()) == (409, {"detail": "session_changed"}), path
    assert client.get("/api/v1/alert-rules", headers={"X-CSRF-Token": new}).status_code == 200
    # Saying nothing stays possible, and so does asking who we are now.
    assert client.get("/api/v1/alert-rules").status_code == 200
    me = client.get(ME, headers={"X-CSRF-Token": old})
    assert me.status_code == 200 and me.json()["organisation"]["id"] == "sextant"


def test_one_organisation_cannot_sign_the_other_out(client: TestClient, app: FastAPI) -> None:
    boreal_token = _login(client).json()["csrf_token"]
    with TestClient(app) as sextant:
        sextant_token = _login(sextant, "admin@sextant.example").json()["csrf_token"]

        crossed = sextant.post(LOGOUT, headers={"X-CSRF-Token": boreal_token})
        assert crossed.status_code == 403

        assert client.post(LOGOUT, headers={"X-CSRF-Token": boreal_token}).status_code == 204
        me = sextant.get(ME)
        assert me.status_code == 200 and me.json()["organisation"]["id"] == "sextant"
        assert me.json()["csrf_token"] == sextant_token


def test_changing_a_password_ends_that_account_s_sessions(
    client: TestClient, app: FastAPI, owner_conn: psycopg.Connection
) -> None:
    _login(client)

    seed_demo_accounts(owner_conn, PASSWORD)
    assert client.get(ME).status_code == 200

    seed_demo_accounts(owner_conn, "another-password-only")
    assert client.get(ME).status_code == 401


def test_a_login_without_content_type_is_refused(client: TestClient) -> None:
    body = f'{{"email": "{ADMIN}", "password": "{PASSWORD}"}}'

    response = client.post(LOGIN, content=body)

    assert response.status_code == 422
    assert "set-cookie" not in response.headers


@pytest.mark.parametrize("fails", [False, True])
def test_organisation_does_not_follow_a_pooled_connection(
    app_url: str, accounts: None, fails: bool
) -> None:
    database = Database(app_url, max_size=1)
    database.open()
    count = "select count(*) from gold.organisation"
    try:
        try:
            with database.org_transaction("boreal") as conn:
                assert conn.execute(count).fetchone() == (1,)
                if fails:
                    raise LookupError
        except LookupError:
            pass
        with database.transaction() as conn:
            assert conn.execute(count).fetchone() == (0,)
    finally:
        database.close()
