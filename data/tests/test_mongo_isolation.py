"""One organisation's MongoDB account cannot reach another organisation's alerts."""

from collections.abc import Callable, Iterator
from functools import partial
from typing import Any
from uuid import uuid4

import pytest
from pymongo import MongoClient
from pymongo.database import Database
from pymongo.errors import DuplicateKeyError, OperationFailure

from pulse_data.__main__ import main
from pulse_data.mongo import (
    ALERTS,
    API_ROLE,
    API_USER,
    JOURNAL,
    AlertsAdmin,
    AlertsUnavailableError,
)

UNAUTHORIZED = 13
AUTHENTICATION_FAILED = 18
Clients = dict[str, MongoClient[dict[str, Any]]]


@pytest.fixture
def clients(mongo_clean: AlertsAdmin, mongo_urls: dict[str, str]) -> Iterator[Clients]:
    """One connection per organisation, each with that organisation's own account."""
    opened: Clients = {
        org_id: MongoClient(url, serverSelectionTimeoutMS=5_000)
        for org_id, url in mongo_urls.items()
    }
    yield opened
    for client in opened.values():
        client.close()


def _refused(operation: Callable[[], object]) -> None:
    """Check that the server itself refuses the operation."""
    with pytest.raises(OperationFailure) as error:
        operation()
    assert error.value.code == UNAUTHORIZED


def _read_own_alerts(url: str, database: str) -> None:
    """Sign in with this address and read the alerts."""
    with MongoClient[dict[str, Any]](url, serverSelectionTimeoutMS=5_000) as client:
        client[database][ALERTS].find_one()


def _privileges(
    database: Database[dict[str, Any]],
) -> dict[tuple[str | None, str | None], set[str]]:
    """Everything the application account may do, through any role it holds."""
    [user] = database.command("usersInfo", API_USER, showPrivileges=True)["users"]
    found: dict[tuple[str | None, str | None], set[str]] = {}
    for privilege in user["inheritedPrivileges"]:
        resource = privilege["resource"]
        key = (resource.get("db"), resource.get("collection"))
        found.setdefault(key, set()).update(privilege["actions"])
    assert user["roles"] == [{"role": API_ROLE, "db": database.name}]
    return found


def _expected(database: str) -> dict[tuple[str, str], set[str]]:
    """The only rights the application needs."""
    return {(database, ALERTS): {"find"}, (database, JOURNAL): {"find", "insert"}}


@pytest.mark.parametrize(("mine", "other"), [("boreal", "sextant"), ("sextant", "boreal")])
def test_an_account_cannot_read_another_organisations_database(
    clients: Clients, mine: str, other: str
) -> None:
    # Its own database answers, so the refusals below do not come from a broken account.
    assert clients[mine][f"pulse_test_{mine}"][ALERTS].find_one() is None
    for collection in (ALERTS, JOURNAL):
        _refused(clients[mine][f"pulse_test_{other}"][collection].find_one)


@pytest.mark.parametrize("org_id", ["boreal", "sextant", "o1", "o2"])
def test_account_privileges_are_exactly_these(alerts_admin: AlertsAdmin, org_id: str) -> None:
    database = alerts_admin.database(org_id)
    assert database.name == f"pulse_test_{org_id}"
    assert _privileges(database) == _expected(database.name)


def test_the_account_cannot_write_alerts_or_rewrite_the_journal(
    clients: Clients, mongo_clean: AlertsAdmin
) -> None:
    own = clients["boreal"]["pulse_test_boreal"]
    own[JOURNAL].insert_one({"action": "created"})  # allowed: the API records each change
    _refused(partial(own[ALERTS].insert_one, {"org_id": "boreal"}))
    _refused(partial(own[JOURNAL].update_one, {}, {"$set": {"action": "deleted"}}))
    _refused(partial(own[JOURNAL].delete_one, {}))
    _refused(own[JOURNAL].drop)
    journal = mongo_clean.database("boreal")[JOURNAL]
    assert [entry["action"] for entry in journal.find()] == ["created"]


def test_setup_can_run_twice_and_changes_a_password(
    alerts_admin: AlertsAdmin, mongo_urls: dict[str, str], mongo_passwords: dict[str, str]
) -> None:
    database = alerts_admin.database("boreal")
    old, new = mongo_passwords["boreal"], "boreal-second-test-passphrase"
    # An extra right given by hand must disappear when the preparation runs again.
    database.command(
        "grantRolesToUser", API_USER, roles=[{"role": "readAnyDatabase", "db": "admin"}]
    )
    try:
        alerts_admin.setup({"boreal": new})
        with pytest.raises(OperationFailure) as error:
            _read_own_alerts(mongo_urls["boreal"], database.name)
        assert error.value.code == AUTHENTICATION_FAILED
        _read_own_alerts(mongo_urls["boreal"].replace(old, new), database.name)
        assert _privileges(database) == _expected(database.name)
    finally:
        alerts_admin.setup({"boreal": old})
    _read_own_alerts(mongo_urls["boreal"], database.name)


def test_setup_repairs_a_role_widened_by_hand(
    alerts_admin: AlertsAdmin, mongo_passwords: dict[str, str]
) -> None:
    database = alerts_admin.database("boreal")
    extra = {"resource": {"db": database.name, "collection": ALERTS}, "actions": ["insert"]}
    database.command("grantPrivilegesToRole", API_ROLE, privileges=[extra])
    alerts_admin.setup({"boreal": mongo_passwords["boreal"]})
    assert _privileges(database) == _expected(database.name)


def test_passwords_never_reach_the_server_log(
    alerts_admin: AlertsAdmin, mongo_passwords: dict[str, str]
) -> None:
    database = alerts_admin.database("boreal")
    server = database.client.admin
    # Both are new on each run: the server keeps its recent log lines between two runs.
    secret = f"boreal-never-in-a-log-{uuid4().hex}"
    start = f"log-test-{uuid4().hex}"
    database.command("dropUser", API_USER)  # so that both createUser and updateUser are logged
    threshold = server.command("profile", -1)["slowms"]
    server.command("profile", 0, slowms=-1)  # log every command
    try:
        server.command("ping", comment=start)
        alerts_admin.setup({"boreal": secret})
        alerts_admin.setup({"boreal": secret})
        log = server.command("getLog", "global")["log"]
    finally:
        server.command("profile", 0, slowms=threshold)
        alerts_admin.setup({"boreal": mongo_passwords["boreal"]})
    lines = log[next(index for index, line in enumerate(log) if start in line) :]
    for command in ("createUser", "updateUser"):
        assert any(command in line for line in lines), command
    assert not any(secret in line for line in lines)


def test_unique_alert_per_rule_and_day(mongo_clean: AlertsAdmin) -> None:
    alerts = mongo_clean.database("boreal")[ALERTS]
    alerts.insert_one({"rule_id": "r1", "date": "2026-12-01"})
    alerts.insert_one({"rule_id": "r1", "date": "2026-12-02"})
    with pytest.raises(DuplicateKeyError):
        alerts.insert_one({"rule_id": "r1", "date": "2026-12-01"})


def test_the_journal_is_indexed_by_time(alerts_admin: AlertsAdmin) -> None:
    indexes = alerts_admin.database("boreal")[JOURNAL].index_information()
    assert [("at", 1)] in [index["key"] for index in indexes.values()]


def test_unreachable_server_is_reported() -> None:
    admin = AlertsAdmin("mongodb://127.0.0.1:1", timeout_ms=200)
    try:
        with pytest.raises(AlertsUnavailableError):
            admin.ping()
        with pytest.raises(AlertsUnavailableError):
            admin.setup({"boreal": "boreal-test-passphrase"})
    finally:
        admin.close()


def test_the_command_prepares_each_organisation(
    alerts_admin: AlertsAdmin, mongo_admin_url: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)
    # The local server uses the published administrator password.
    monkeypatch.setenv("PULSE_LOCAL_DEMO", "true")
    monkeypatch.setenv("MONGO_ADMIN_URL", mongo_admin_url)
    monkeypatch.setenv("PULSE_MONGO_PREFIX", "pulse_test_cli")
    monkeypatch.setenv("PULSE_MONGO_PASSWORD_BOREAL", "boreal-command-passphrase")
    monkeypatch.setenv("PULSE_MONGO_PASSWORD_SEXTANT", "sextant-command-passphrase")
    server = alerts_admin.database("boreal").client
    names = ("pulse_test_cli_boreal", "pulse_test_cli_sextant")
    try:
        assert main(["setup-alerts"]) == 0
        for name in names:
            assert _privileges(server[name]) == _expected(name)
    finally:
        for name in names:
            server[name].command("dropAllUsersFromDatabase")
            server[name].command("dropAllRolesFromDatabase")
            server.drop_database(name)


def test_the_command_reports_a_refused_administrator(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], mongo_admin_url: str
) -> None:
    wrong = "not-the-administrator-password"  # pragma: allowlist secret
    address = mongo_admin_url.split("@")[-1]
    monkeypatch.setenv("MONGO_ADMIN_URL", f"mongodb://pulse_admin:{wrong}@{address}")
    monkeypatch.setenv("PULSE_MONGO_PREFIX", "pulse_test_cli")
    monkeypatch.setenv("PULSE_MONGO_PASSWORD_BOREAL", "boreal-command-passphrase")
    monkeypatch.setenv("PULSE_MONGO_PASSWORD_SEXTANT", "sextant-command-passphrase")
    assert main(["setup-alerts"]) == 1
    printed = capsys.readouterr().err
    assert "MongoDB" in printed
    assert wrong not in printed
