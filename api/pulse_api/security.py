"""Passwords and random tokens."""

import hashlib
import secrets

from argon2 import PasswordHasher
from argon2.exceptions import Argon2Error, InvalidHashError

_HASHER = PasswordHasher()
# Verified when the e-mail is unknown, so that both failures take a similar time.
_DUMMY_HASH = _HASHER.hash(secrets.token_urlsafe(32))


def verify_password(password_hash: str | None, password: str) -> bool:
    """Check a password; `None` means there is no such account."""
    try:
        _HASHER.verify(password_hash or _DUMMY_HASH, password)
    except (Argon2Error, InvalidHashError):
        return False
    return password_hash is not None


def new_token() -> str:
    """A random value that cannot be guessed."""
    return secrets.token_urlsafe(32)


def token_digest(token: str) -> str:
    """What is stored in place of a session token."""
    return hashlib.sha256(token.encode()).hexdigest()
