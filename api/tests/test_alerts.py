"""Routes of the alert rules, the alerts and the history of changes."""

import time
import uuid
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from typing import Any

import psycopg
import pytest
from argon2 import PasswordHasher
from conftest import PASSWORD
from fastapi import FastAPI
from fastapi.testclient import TestClient

from pulse_api.alert_store import AlertStore, OrgAlerts
from pulse_api.config import Settings
from pulse_api.main import create_app
from pulse_data.mongo import ALERTS, JOURNAL, AlertsAdmin

ALERTS_URL = "/api/v1/alerts"
RULES_URL = "/api/v1/alert-rules"
JOURNAL_URL = "/api/v1/alert-journal"
ONE_RULE_URL = f"{RULES_URL}/{uuid.UUID(int=1)}"
ADMIN_ROUTES: list[tuple[str, str, dict[str, Any] | None]] = [
    ("GET", RULES_URL, None),
    ("POST", RULES_URL, {"channel": "alpha", "drop_percent": 25}),
    ("PATCH", ONE_RULE_URL, {"active": False}),
    ("DELETE", ONE_RULE_URL, None),
    ("GET", JOURNAL_URL, None),
]
ALL_ROUTES = [("GET", ALERTS_URL, None), *ADMIN_ROUTES]


@pytest.fixture
def analyst(owner_conn: psycopg.Connection, dataset: None) -> None:
    """A second account in o1, without the administrator's rights."""
    owner_conn.execute(
        "insert into app.user_account (org_id, email, password_hash, role)"
        " values ('o1', 'analyst@o1.example', %s, 'analyst')",
        (PasswordHasher().hash(PASSWORD),),
    )


@pytest.fixture
def alerts_app(
    app_url: str, analyst: None, mongo_clean: AlertsAdmin, mongo_urls: dict[str, str]
) -> FastAPI:
    """The application with the alert accounts of o1 and o2."""
    urls = {org_id: mongo_urls[org_id] for org_id in ("o1", "o2")}
    return create_app(Settings(database_url=app_url, cookie_secure=False, mongo_urls=urls))


def _sign_in(client: TestClient, email: str) -> TestClient:
    """Open a session and send its CSRF token with every later request."""
    response = client.post("/api/v1/auth/login", json={"email": email, "password": PASSWORD})
    assert response.status_code == 200
    client.headers["X-CSRF-Token"] = response.json()["csrf_token"]
    return client


@pytest.fixture
def admin(alerts_app: FastAPI) -> Iterator[TestClient]:
    """The administrator of o1; this client also opens and closes the application."""
    with TestClient(alerts_app) as client:
        yield _sign_in(client, "admin@o1.example")


@pytest.fixture
def other_admin(alerts_app: FastAPI, admin: TestClient) -> TestClient:
    """The administrator of o2."""
    return _sign_in(TestClient(alerts_app), "admin@o2.example")


def _create(client: TestClient, channel: str = "alpha", drop_percent: int = 25) -> str:
    response = client.post(RULES_URL, json={"channel": channel, "drop_percent": drop_percent})
    assert response.status_code == 201, response.text
    return str(response.json()["id"])


def _actions(client: TestClient) -> list[str]:
    return [entry["action"] for entry in client.get(JOURNAL_URL).json()]


def _table(conn: psycopg.Connection) -> list[tuple[Any, ...]]:
    return conn.execute(
        "select org_id, channel_id, drop_percent, active from app.alert_rule"
        " order by org_id, channel_id, drop_percent"
    ).fetchall()


def _plant_alert(store: AlertsAdmin, rule_id: str, org_id: str = "o1") -> None:
    store.database(org_id)[ALERTS].insert_one(
        {
            "org_id": org_id,
            "rule_id": rule_id,
            "date": "2026-12-01",
            "channel_id": "alpha",
            "channel_name": "Alpha",
            "drop_percent": 25,
            "average_audience": 600,
            "reference_audience": 1000,
            "drop": 0.4,
            "created_at": datetime.now(UTC),
        }
    )


@pytest.mark.parametrize(("method", "url", "body"), ALL_ROUTES)
def test_every_route_needs_a_session(
    admin: TestClient, alerts_app: FastAPI, method: str, url: str, body: dict[str, Any] | None
) -> None:
    response = TestClient(alerts_app).request(method, url, json=body)

    assert (response.status_code, response.json()) == (401, {"detail": "not_authenticated"})


def test_an_analyst_reads_alerts_but_no_rule_or_journal(
    admin: TestClient, alerts_app: FastAPI, owner_conn: psycopg.Connection
) -> None:
    analyst = _sign_in(TestClient(alerts_app), "analyst@o1.example")

    assert analyst.get(ALERTS_URL).status_code == 200
    for method, url, body in ADMIN_ROUTES:
        response = analyst.request(method, url, json=body)
        assert (response.status_code, response.json()) == (403, {"detail": "forbidden"}), url
    assert _table(owner_conn) == []


def test_every_change_needs_the_csrf_token(
    admin: TestClient, owner_conn: psycopg.Connection
) -> None:
    rule_id = _create(admin)
    del admin.headers["X-CSRF-Token"]
    changes: list[tuple[str, str, dict[str, Any] | None]] = [
        ("POST", RULES_URL, {"channel": "delta", "drop_percent": 25}),
        ("PATCH", f"{RULES_URL}/{rule_id}", {"active": False}),
        ("DELETE", f"{RULES_URL}/{rule_id}", None),
    ]

    for method, url, body in changes:
        response = admin.request(method, url, json=body)
        assert (response.status_code, response.json()) == (403, {"detail": "bad_csrf"}), method

    assert _table(owner_conn) == [("o1", "alpha", 25, True)]
    assert _actions(admin) == ["created"]


def test_creating_a_rule_records_who_did_it(admin: TestClient) -> None:
    response = admin.post(RULES_URL, json={"channel": "alpha", "drop_percent": 25})

    assert response.status_code == 201
    rule = response.json()
    assert rule == {
        "id": rule["id"],
        "channel_id": "alpha",
        "channel_name": "Alpha",
        "drop_percent": 25,
        "active": True,
    }
    assert admin.get(RULES_URL).json() == [rule]
    [entry] = admin.get(JOURNAL_URL).json()
    at = datetime.fromisoformat(entry.pop("at"))
    assert at.tzinfo is not None
    assert entry.pop("id")
    assert entry == {
        "actor": "admin@o1.example",
        "action": "created",
        "channel_id": "alpha",
        "channel_name": "Alpha",
        "drop_percent": 25,
    }


def test_rules_follow_the_channel_order_then_the_threshold(admin: TestClient) -> None:
    _create(admin, "delta", 10)
    _create(admin, "alpha", 50)
    _create(admin, "alpha", 5)

    found = [(r["channel_id"], r["drop_percent"]) for r in admin.get(RULES_URL).json()]

    assert found == [("alpha", 5), ("alpha", 50), ("delta", 10)]


@pytest.mark.parametrize("channel", ["beta", "gamma", "nope"])
def test_a_foreign_channel_answers_like_a_missing_one(
    admin: TestClient, owner_conn: psycopg.Connection, channel: str
) -> None:
    response = admin.post(RULES_URL, json={"channel": channel, "drop_percent": 25})

    assert (response.status_code, response.json()) == (422, {"detail": "unknown_channel"})
    assert _table(owner_conn) == []


def test_a_foreign_rule_answers_like_a_missing_one(
    admin: TestClient, other_admin: TestClient, owner_conn: psycopg.Connection
) -> None:
    rule_id = _create(admin)

    for url in (f"{RULES_URL}/{rule_id}", ONE_RULE_URL):
        for method, body in (("PATCH", {"active": False}), ("DELETE", None)):
            response = other_admin.request(method, url, json=body)
            assert (response.status_code, response.json()) == (404, {"detail": "unknown_rule"})

    assert _table(owner_conn) == [("o1", "alpha", 25, True)]
    assert _actions(other_admin) == []


def test_lists_show_my_organisation_only(
    admin: TestClient, other_admin: TestClient, mongo_clean: AlertsAdmin
) -> None:
    _plant_alert(mongo_clean, _create(admin))

    assert len(admin.get(ALERTS_URL).json()) == 1
    for url in (ALERTS_URL, RULES_URL, JOURNAL_URL):
        assert other_admin.get(url).json() == [], url


def test_alerts_show_only_the_documented_fields(
    admin: TestClient, mongo_clean: AlertsAdmin
) -> None:
    _plant_alert(mongo_clean, "r1")

    assert admin.get(ALERTS_URL).json() == [
        {
            "rule_id": "r1",
            "date": "2026-12-01",
            "channel_id": "alpha",
            "channel_name": "Alpha",
            "drop_percent": 25,
            "average_audience": 600,
            "reference_audience": 1000,
            "drop": 0.4,
        }
    ]


def test_a_duplicate_rule_is_refused_once_recorded(admin: TestClient) -> None:
    _create(admin)

    response = admin.post(RULES_URL, json={"channel": "alpha", "drop_percent": 25})

    assert (response.status_code, response.json()) == (409, {"detail": "duplicate_rule"})
    assert _actions(admin) == ["created"]


def test_parallel_identical_creations_make_one_rule(
    admin: TestClient, owner_conn: psycopg.Connection
) -> None:
    body = {"channel": "alpha", "drop_percent": 25}
    with ThreadPoolExecutor(max_workers=5) as pool:
        codes = list(pool.map(lambda _: admin.post(RULES_URL, json=body).status_code, range(5)))

    assert sorted(codes) == [201, 409, 409, 409, 409]
    assert _table(owner_conn) == [("o1", "alpha", 25, True)]
    assert _actions(admin) == ["created"]


@pytest.mark.parametrize(
    "body",
    [
        {"channel": "alpha", "drop_percent": 0},
        {"channel": "alpha", "drop_percent": 91},
        {"channel": "alpha", "drop_percent": 25.5},
        {"channel": "alpha", "drop_percent": "25"},
        {"channel": "alpha", "drop_percent": True},
        {"channel": "alpha", "drop_percent": 25, "org_id": "o2"},
        {"channel": "", "drop_percent": 25},
        {"channel": "a\x00b", "drop_percent": 25},
        {"channel": {"$ne": None}, "drop_percent": 25},
    ],
)
def test_invalid_new_rules_are_refused(
    admin: TestClient, owner_conn: psycopg.Connection, body: dict[str, Any]
) -> None:
    assert admin.post(RULES_URL, json=body).status_code == 422
    assert _table(owner_conn) == []


@pytest.mark.parametrize(
    "body", [{"active": "yes"}, {"active": 0}, {}, {"active": False, "drop_percent": 5}]
)
def test_invalid_changes_are_refused(
    admin: TestClient, owner_conn: psycopg.Connection, body: dict[str, Any]
) -> None:
    rule_id = _create(admin)

    assert admin.patch(f"{RULES_URL}/{rule_id}", json=body).status_code == 422
    assert _table(owner_conn) == [("o1", "alpha", 25, True)]


def test_activation_changes_are_recorded_once(admin: TestClient) -> None:
    url = f"{RULES_URL}/{_create(admin)}"

    first = admin.patch(url, json={"active": False})
    assert (first.status_code, first.json()["active"]) == (200, False)
    again = admin.patch(url, json={"active": False})
    assert (again.status_code, again.json()["active"]) == (200, False)
    assert admin.patch(url, json={"active": True}).json()["active"] is True

    assert _actions(admin) == ["activated", "deactivated", "created"]


def test_deleting_a_rule_keeps_its_alerts(
    admin: TestClient, mongo_clean: AlertsAdmin, owner_conn: psycopg.Connection
) -> None:
    rule_id = _create(admin)
    _plant_alert(mongo_clean, rule_id)

    response = admin.delete(f"{RULES_URL}/{rule_id}")

    assert response.status_code == 204
    assert _table(owner_conn) == []
    assert len(admin.get(ALERTS_URL).json()) == 1
    assert _actions(admin) == ["deleted", "created"]


def _without_mongo(app_url: str, timeout_ms: int | None = None) -> FastAPI:
    """The application when nothing listens where MongoDB should be.

    A shorter `timeout_ms` gives the same refusals sooner, for tests not about how long they take.
    """
    urls = {org_id: f"mongodb://127.0.0.1:1/pulse_test_{org_id}" for org_id in ("o1", "o2")}
    app = create_app(Settings(database_url=app_url, cookie_secure=False, mongo_urls=urls))
    if timeout_ms is not None:
        app.state.alerts = AlertStore(urls, timeout_ms=timeout_ms)
    return app


def test_nothing_changes_when_the_journal_cannot_be_written(
    admin: TestClient, app_url: str, owner_conn: psycopg.Connection
) -> None:
    rule_id = _create(admin)

    with TestClient(_without_mongo(app_url, timeout_ms=300)) as client:
        cut_off = _sign_in(client, "admin@o1.example")
        changes: list[tuple[str, str, dict[str, Any] | None]] = [
            ("POST", RULES_URL, {"channel": "delta", "drop_percent": 25}),
            ("PATCH", f"{RULES_URL}/{rule_id}", {"active": False}),
            ("DELETE", f"{RULES_URL}/{rule_id}", None),
        ]
        for method, url, body in changes:
            response = cut_off.request(method, url, json=body)
            assert (response.status_code, response.json()) == (
                503,
                {"detail": "alerts_unavailable"},
            ), method

    assert _table(owner_conn) == [("o1", "alpha", 25, True)]


def test_without_mongo_the_overview_and_the_rules_still_answer(
    admin: TestClient, app_url: str
) -> None:
    _create(admin)

    with TestClient(_without_mongo(app_url, timeout_ms=300)) as client:
        cut_off = _sign_in(client, "admin@o1.example")
        assert cut_off.get("/api/v1/overview").status_code == 200
        assert len(cut_off.get(RULES_URL).json()) == 1
        for url in (ALERTS_URL, JOURNAL_URL):
            response = cut_off.get(url)
            assert (response.status_code, response.json()) == (
                503,
                {"detail": "alerts_unavailable"},
            )


def test_the_journal_keeps_what_it_says(admin: TestClient, mongo_clean: AlertsAdmin) -> None:
    _create(admin)

    [stored] = mongo_clean.database("o1")[JOURNAL].find()

    assert stored["org_id"] == "o1"
    assert mongo_clean.database("o2")[JOURNAL].count_documents({}) == 0


def test_a_change_waiting_behind_another_does_not_look_like_an_outage(
    admin: TestClient, alerts_app: FastAPI, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("pulse_api.alert_store._TURN_SECONDS", 0.05)

    with alerts_app.state.alerts.changing("o1"):
        response = admin.post(RULES_URL, json={"channel": "alpha", "drop_percent": 25})

    assert response.status_code == 503
    assert response.json() == {"detail": "alerts_busy"}
    assert admin.get(RULES_URL).json() == []


def _overview_codes_during(
    changer: TestClient, reader: TestClient, thresholds: range
) -> tuple[list[int], list[int]]:
    """Create many rules at once and keep asking for the other organisation's overview."""

    def change(drop_percent: int) -> int:
        body = {"channel": "alpha", "drop_percent": drop_percent}
        return int(changer.post(RULES_URL, json=body).status_code)

    seen: list[int] = []
    with ThreadPoolExecutor(max_workers=len(thresholds)) as pool:
        changes = [pool.submit(change, drop_percent) for drop_percent in thresholds]
        while not all(future.done() for future in changes):
            time.sleep(0.2)
            seen.append(reader.get("/api/v1/overview").status_code)
    return [future.result() for future in changes], seen


def test_changes_during_an_outage_do_not_take_the_other_organisations_overview(
    alerts_app: FastAPI,
    app_url: str,
    owner_conn: psycopg.Connection,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # About one change at a time: the limit on requests at once must not hide its removal.
    monkeypatch.setattr("pulse_api.alert_store._AT_ONCE", 20)
    app = _without_mongo(app_url)
    with TestClient(app) as client:
        changer = _sign_in(client, "admin@o1.example")
        reader = _sign_in(TestClient(app), "admin@o2.example")

        changes, seen = _overview_codes_during(changer, reader, range(1, 21))

    assert set(changes) == {503}
    assert seen and set(seen) == {200}
    assert _table(owner_conn) == []


def test_a_stalled_history_does_not_take_the_other_organisations_overview(
    admin: TestClient, other_admin: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    def stalled(*args: object, **kwargs: object) -> None:
        time.sleep(2)

    # MongoDB answers, but every write of the history hangs.
    monkeypatch.setattr(OrgAlerts, "record", stalled)
    monkeypatch.setattr("pulse_api.alert_store._AT_ONCE", 20)

    changes, seen = _overview_codes_during(admin, other_admin, range(1, 21))

    assert set(changes) <= {201, 503}
    assert 201 in changes
    assert seen and set(seen) == {200}
