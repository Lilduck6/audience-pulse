"""Demonstration accounts created next to the data."""

import os
from datetime import date
from pathlib import Path

import psycopg
import pytest
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

from pulse_data.__main__ import main
from pulse_data.accounts import PUBLISHED_PASSWORD, seed_demo_accounts
from pulse_data.load import load

PASSWORD = "test-password-only"  # pragma: allowlist secret
ARGUMENTS = ["load", "--days", "1", "--end", "2026-11-30"]


def _accounts(conn: psycopg.Connection) -> list[tuple[str, str, str]]:
    return conn.execute(
        "select email, role, org_id from app.user_account order by email"
    ).fetchall()


@pytest.fixture
def database(
    owner_conn: psycopg.Connection, test_database_url: str, monkeypatch: pytest.MonkeyPatch
) -> psycopg.Connection:
    monkeypatch.setenv("DATABASE_URL", test_database_url)
    for name in [n for n in os.environ if n.startswith("PULSE_PASSWORD_")]:
        monkeypatch.delenv(name)
    monkeypatch.delenv("PULSE_DEMO_PASSWORD", raising=False)
    monkeypatch.setenv("PULSE_LOCAL_DEMO", "true")
    return owner_conn


def test_one_account_per_role_and_organisation_and_rerun_is_harmless(
    owner_conn: psycopg.Connection,
) -> None:
    load(owner_conn, end=date(2026, 11, 30), days=1)
    seed_demo_accounts(owner_conn, "first-password-1")
    seed_demo_accounts(owner_conn, PASSWORD)

    assert _accounts(owner_conn) == [
        ("admin@boreal.example", "admin", "boreal"),
        ("admin@sextant.example", "admin", "sextant"),
        ("analyst@boreal.example", "analyst", "boreal"),
        ("analyst@sextant.example", "analyst", "sextant"),
    ]
    row = owner_conn.execute("select password_hash from app.user_account limit 1").fetchone()
    assert row is not None and PasswordHasher().verify(row[0], PASSWORD)


def test_short_password_is_refused(owner_conn: psycopg.Connection) -> None:
    with pytest.raises(ValueError, match="12"):
        seed_demo_accounts(owner_conn, "elevenchars")


def test_load_creates_accounts_only_when_a_password_is_given(
    database: psycopg.Connection, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert main(ARGUMENTS) == 0
    assert _accounts(database) == []

    monkeypatch.setenv("PULSE_DEMO_PASSWORD", PASSWORD)
    assert main([*ARGUMENTS, "--if-empty"]) == 0
    assert len(_accounts(database)) == 4


def test_load_with_a_short_password_changes_nothing(
    database: psycopg.Connection,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setenv("PULSE_DEMO_PASSWORD", "short")

    assert main(ARGUMENTS) == 2
    assert "PULSE_DEMO_PASSWORD" in capsys.readouterr().err
    assert database.execute("select count(*) from gold.load_batch").fetchone() == (0,)


OWN = {
    "PULSE_PASSWORD_BOREAL_ADMIN": "boreal-admin-secret",  # pragma: allowlist secret
    "PULSE_PASSWORD_BOREAL_ANALYST": "boreal-analyst-secret",  # pragma: allowlist secret
    "PULSE_PASSWORD_SEXTANT_ADMIN": "sextant-admin-secret",  # pragma: allowlist secret
    "PULSE_PASSWORD_SEXTANT_ANALYST": "sextant-analyst-secret",  # pragma: allowlist secret
}


def _set(monkeypatch: pytest.MonkeyPatch, values: dict[str, str]) -> None:
    for name, value in values.items():
        monkeypatch.setenv(name, value)


def test_outside_a_local_demo_each_account_has_its_own_password(
    database: psycopg.Connection, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("PULSE_LOCAL_DEMO")
    _set(monkeypatch, OWN)

    assert main(ARGUMENTS) == 0

    stored: dict[str, str] = dict(
        database.execute("select email, password_hash from app.user_account").fetchall()
    )
    assert len(stored) == 4
    hasher = PasswordHasher()
    assert hasher.verify(stored["admin@sextant.example"], "sextant-admin-secret")
    with pytest.raises(VerifyMismatchError):
        hasher.verify(stored["admin@sextant.example"], "boreal-admin-secret")


@pytest.mark.parametrize(
    "values",
    [
        {"PULSE_DEMO_PASSWORD": "one-password-for-all"},  # pragma: allowlist secret
        {k: v for k, v in OWN.items() if k != "PULSE_PASSWORD_BOREAL_ADMIN"},
        {**OWN, "PULSE_PASSWORD_BOREAL_ADMIN": "sextant-admin-secret"},  # pragma: allowlist secret
        {**OWN, "PULSE_PASSWORD_BOREAL_ADMIN": "short"},  # pragma: allowlist secret
        {**OWN, "PULSE_PASSWORD_BOREAL_ADMIN": "pulse_demo_local_only"},  # pragma: allowlist secret
    ],
    ids=["shared", "incomplete", "duplicated", "short", "published-example"],
)
def test_outside_a_local_demo_weak_account_passwords_change_nothing(
    database: psycopg.Connection,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    values: dict[str, str],
) -> None:
    monkeypatch.delenv("PULSE_LOCAL_DEMO")
    _set(monkeypatch, values)

    assert main(ARGUMENTS) == 2
    error = capsys.readouterr().err
    assert "PULSE_" in error
    assert not [value for value in values.values() if value in error]
    assert database.execute("select count(*) from gold.load_batch").fetchone() == (0,)


def test_the_refused_example_password_is_the_one_actually_published() -> None:
    example = (Path(__file__).parents[2] / ".env.example").read_text(encoding="utf-8")

    assert f"PULSE_DEMO_PASSWORD={PUBLISHED_PASSWORD} " in example
