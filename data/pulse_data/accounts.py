"""The demonstration accounts: one per role and per organisation."""

from collections.abc import Mapping

import psycopg
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError

from pulse_data.tenants import ORGANISATIONS

MINIMUM_PASSWORD_LENGTH = 12
# Local only: the value written in .env.example, therefore known to anyone who reads it.
PUBLISHED_PASSWORD = "pulse_demo_local_only"  # pragma: allowlist secret
_ACCOUNTS = {
    f"{role}@{organisation.org_id}.example": (organisation.org_id, role)
    for organisation in ORGANISATIONS
    for role in ("admin", "analyst")
}


class AccountPasswordsError(ValueError):
    """The environment does not give acceptable passwords. The message never quotes one."""


def _check_length(name: str, password: str) -> None:
    """Refuse a password under the minimum length, naming where it came from."""
    if len(password) < MINIMUM_PASSWORD_LENGTH:
        raise AccountPasswordsError(f"{name} needs at least {MINIMUM_PASSWORD_LENGTH} characters.")


def passwords_from_env(environ: Mapping[str, str]) -> dict[str, str]:
    """Return the password of each account by e-mail, or nothing when none is asked for.

    One shared password is accepted only for a declared local demonstration. Anywhere else each
    account has its own, so that knowing one organisation's password does not open the other.
    """
    shared = environ.get("PULSE_DEMO_PASSWORD")
    if environ.get("PULSE_LOCAL_DEMO") == "true":
        if not shared:
            return {}
        _check_length("PULSE_DEMO_PASSWORD", shared)
        return dict.fromkeys(_ACCOUNTS, shared)

    names = {
        email: f"PULSE_PASSWORD_{org_id}_{role}".upper()
        for email, (org_id, role) in _ACCOUNTS.items()
    }
    given = {email: environ.get(name, "") for email, name in names.items()}
    if not shared and not any(given.values()):
        return {}
    missing = [names[email] for email, password in given.items() if not password]
    if missing:
        raise AccountPasswordsError(
            f"Set {', '.join(missing)}. A single PULSE_DEMO_PASSWORD is accepted only with"
            " PULSE_LOCAL_DEMO=true, on your own machine."
        )
    for email, password in given.items():
        _check_length(names[email], password)
        if password == PUBLISHED_PASSWORD:
            raise AccountPasswordsError(f"{names[email]} is the published example value.")
    if len(set(given.values())) != len(given):
        raise AccountPasswordsError("The PULSE_PASSWORD_* values must all differ.")
    return given


def _matches(password_hash: str, password: str) -> bool:
    """Tell whether the stored hash is already the one of this password."""
    try:
        return PasswordHasher().verify(password_hash, password)
    except (VerifyMismatchError, InvalidHashError):
        return False


def seed_demo_accounts(conn: psycopg.Connection, passwords: str | Mapping[str, str]) -> None:
    """Create or update the `<role>@<organisation>.example` accounts.

    A single string gives every account that password. An account whose password, organisation or
    role changes loses its open sessions; an unchanged account keeps them.
    """
    if isinstance(passwords, str):
        passwords = dict.fromkeys(_ACCOUNTS, passwords)
    for email in _ACCOUNTS:
        _check_length(email, passwords[email])
    hasher = PasswordHasher()
    with conn.transaction():
        for email, (org_id, role) in _ACCOUNTS.items():
            current = conn.execute(
                "select org_id, role, password_hash from app.user_account where email = %s",
                (email,),
            ).fetchone()
            if current and current[:2] == (org_id, role) and _matches(current[2], passwords[email]):
                continue
            saved = conn.execute(
                "insert into app.user_account (org_id, email, password_hash, role)"
                " values (%s, %s, %s, %s) on conflict (email) do update set"
                " org_id = excluded.org_id, password_hash = excluded.password_hash,"
                " role = excluded.role returning user_id",
                (org_id, email, hasher.hash(passwords[email]), role),
            ).fetchone()
            assert saved is not None
            conn.execute("delete from app.session where user_id = %s", (saved[0],))
