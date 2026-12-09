"""Application settings."""

from collections.abc import Mapping
from dataclasses import dataclass, field

# One address per organisation, each with that organisation's own account.
_MONGO_PREFIX = "API_MONGO_URL_"


@dataclass(frozen=True)
class Settings:
    """Everything the API needs to start. MongoDB is optional: only alerts need it."""

    # Both hold passwords: they stay out of the printed form of the settings.
    database_url: str = field(repr=False)
    cookie_secure: bool = True
    session_hours: int = 8
    pool_max_size: int = 5
    mongo_urls: Mapping[str, str] = field(default_factory=dict, repr=False)

    @classmethod
    def from_env(cls, environ: Mapping[str, str]) -> "Settings":
        """Read the settings; only the exact value `false` turns the secure cookie off."""
        url = environ.get("API_DATABASE_URL")
        if not url:
            raise RuntimeError("API_DATABASE_URL is not set (see .env.example)")
        mongo_urls = {
            name.removeprefix(_MONGO_PREFIX).lower(): value
            for name, value in environ.items()
            if name.startswith(_MONGO_PREFIX) and value
        }
        return cls(
            database_url=url,
            cookie_secure=environ.get("PULSE_COOKIE_SECURE") != "false",
            mongo_urls=mongo_urls,
        )
