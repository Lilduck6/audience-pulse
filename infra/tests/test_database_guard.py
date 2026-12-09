"""The test suite must never reset a role password on a server that is not a throwaway one."""

import os

import pytest
from infra.database_guard import app_password_for, check_mongo_members, check_mongo_server

REMOTE = "postgresql://owner@db.example.com:5432/pulse"


@pytest.mark.parametrize(
    "url",
    ["mongodb://a@127.0.0.1:27017", "mongodb://a@localhost", "mongodb://a@[::1]:27017"],
)
def test_a_local_mongodb_server_is_accepted(url: str) -> None:
    check_mongo_server(url, {})


def test_the_ci_mongodb_service_is_accepted() -> None:
    check_mongo_server("mongodb://a@mongo:27017", {"CI": "true"})


@pytest.mark.parametrize(
    ("url", "environ"),
    [
        ("mongodb://a@db.example.com", {}),
        ("mongodb://a@db.example.com", {"CI": "true"}),
        ("mongodb+srv://a@localhost", {}),
        ("mongodb://a@localhost,db.example.com", {}),
        ("mongodb://a@mongo:27017", {}),
        # A password that looks like a local host must not pass for one.
        ("mongodb://a:localhost@db.example.com", {}),  # pragma: allowlist secret
    ],
)
def test_another_mongodb_server_is_refused(url: str, environ: dict[str, str]) -> None:
    with pytest.raises(RuntimeError, match="not local"):
        check_mongo_server(url, environ)


@pytest.mark.parametrize("host", ["127.0.0.1", "localhost", "[::1]"])
@pytest.mark.parametrize("environ", [{}, {"PULSE_APP_PASSWORD": ""}])
def test_the_tests_never_choose_a_password_themselves(host: str, environ: dict[str, str]) -> None:
    with pytest.raises(RuntimeError, match="PULSE_APP_PASSWORD is not set"):
        app_password_for(f"postgresql://owner@{host}:5432/pulse", environ)


def test_the_ci_database_without_a_password_says_what_is_missing() -> None:
    with pytest.raises(RuntimeError, match="PULSE_APP_PASSWORD is not set"):
        app_password_for("postgresql://owner@db:5432/pulse", {"CI": "true"})


def test_a_local_server_uses_the_given_password() -> None:
    environ = {"PULSE_APP_PASSWORD": "chosen"}  # pragma: allowlist secret
    assert app_password_for("postgresql://owner@localhost/pulse", environ) == "chosen"


@pytest.mark.parametrize(
    "environ",
    [{}, {"PULSE_APP_PASSWORD": "chosen"}, {"CI": "true"}],  # pragma: allowlist secret
)
def test_a_remote_server_is_refused(environ: dict[str, str]) -> None:
    with pytest.raises(RuntimeError, match="not local"):
        app_password_for(REMOTE, environ)


def test_a_remote_server_hidden_in_pghost_is_refused() -> None:
    with pytest.raises(RuntimeError, match="not local"):
        app_password_for("dbname=pulse", {"PGHOST": "db.example.com"})


def test_a_ci_database_with_its_own_password_is_accepted() -> None:
    environ = {"CI": "true", "PULSE_APP_PASSWORD": "chosen"}  # pragma: allowlist secret
    assert app_password_for("postgresql://owner@db:5432/pulse", environ) == "chosen"


# What a server answers to "hello". A replica set lists its members, and the driver follows them.
@pytest.mark.parametrize(
    "answer",
    [
        {},
        {"setName": "rs", "hosts": ["127.0.0.1:27017", "localhost:27018"]},
        {"setName": "rs", "hosts": ["[::1]:27017"], "primary": "[::1]:27017"},
    ],
)
def test_a_mongodb_that_keeps_the_driver_here_is_accepted(answer: dict[str, object]) -> None:
    check_mongo_members("mongodb://a@127.0.0.1:27017", {}, ask=lambda _: answer)


@pytest.mark.parametrize(
    "answer",
    [
        {"setName": "rs", "hosts": ["db.example.com:27017"]},
        {"setName": "rs", "hosts": ["127.0.0.1:27017"], "passives": ["db.example.com:27017"]},
        {"setName": "rs", "hosts": ["127.0.0.1:27017"], "arbiters": ["db.example.com:27017"]},
        {"setName": "rs", "primary": "db.example.com:27017"},
        {"setName": "rs", "hosts": ["mongo:27017"]},
    ],
)
def test_a_mongodb_that_would_lead_the_driver_elsewhere_is_refused(
    answer: dict[str, object],
) -> None:
    with pytest.raises(RuntimeError, match="Refusing"):
        check_mongo_members("mongodb://a@127.0.0.1:27017", {}, ask=lambda _: answer)


def test_the_ci_mongodb_service_may_name_itself() -> None:
    answer = {"setName": "rs", "hosts": ["mongo:27017"]}
    check_mongo_members("mongodb://a@mongo:27017", {"CI": "true"}, ask=lambda _: answer)


def test_the_real_test_server_is_asked_and_accepted(mongo_admin_url: str) -> None:
    check_mongo_members(mongo_admin_url, os.environ)
