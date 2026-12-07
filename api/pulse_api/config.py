"""Application settings."""

from collections.abc import Mapping
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    """Everything the API needs to start."""

    database_url: str
    cookie_secure: bool = True
    session_hours: int = 8
    pool_max_size: int = 5

    @classmethod
    def from_env(cls, environ: Mapping[str, str]) -> "Settings":
        """Read the settings; only the exact value `false` turns the secure cookie off."""
        url = environ.get("API_DATABASE_URL")
        if not url:
            raise RuntimeError("API_DATABASE_URL is not set (see .env.example)")
        return cls(database_url=url, cookie_secure=environ.get("PULSE_COOKIE_SECURE") != "false")
