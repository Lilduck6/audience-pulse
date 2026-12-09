"""MongoDB administration: one database, role and account per organisation, and alerts."""

import re
from collections.abc import Iterator, Mapping, Sequence
from contextlib import contextmanager
from datetime import UTC, datetime
from typing import Any
from urllib.parse import unquote, urlsplit

from pymongo import ASCENDING, MongoClient, UpdateOne
from pymongo.database import Database
from pymongo.errors import PyMongoError

from pulse_data.accounts import MINIMUM_PASSWORD_LENGTH
from pulse_data.alerts import Alert
from pulse_data.tenants import ORGANISATIONS

ALERTS = "alerts"
JOURNAL = "rule_journal"
API_USER = "pulse_api"
API_ROLE = "pulse_alerts_api"

DEFAULT_PREFIX = "pulse"
# Characters that never need escaping inside a connection address.
_SAFE_PASSWORD = re.compile(r"[A-Za-z0-9_-]+")
# Local only: the values written in .env.example, therefore known to anyone who reads it.
_PUBLISHED_PASSWORDS = frozenset(
    {
        "pulse_mongo_local_dev_only",  # pragma: allowlist secret
        "pulse_mongo_boreal_local_only",  # pragma: allowlist secret
        "pulse_mongo_sextant_local_only",  # pragma: allowlist secret
    }
)


class MongoSettingsError(ValueError):
    """The environment does not give usable MongoDB settings. The message never quotes one."""


class AlertsUnavailableError(RuntimeError):
    """MongoDB did not answer, or refused the operation."""


def _administrator_password(url: str) -> str:
    """Return the password written in the administrator address, or nothing."""
    try:
        return unquote(urlsplit(url).password or "")
    except ValueError:
        return ""  # AlertsAdmin.from_env reports an unusable address.


def mongo_passwords_from_env(environ: Mapping[str, str]) -> dict[str, str]:
    """Return the password of each organisation's account, or refuse the settings."""
    local_demo = environ.get("PULSE_LOCAL_DEMO") == "true"
    administrator = _administrator_password(environ.get("MONGO_ADMIN_URL", ""))
    if administrator in _PUBLISHED_PASSWORDS and not local_demo:
        raise MongoSettingsError(
            "The MongoDB administrator password is the published example value: change"
            " PULSE_MONGO_ADMIN_PASSWORD, which Compose writes into MONGO_ADMIN_URL."
        )
    names = {
        organisation.org_id: f"PULSE_MONGO_PASSWORD_{organisation.org_id}".upper()
        for organisation in ORGANISATIONS
    }
    passwords = {org_id: environ.get(name, "") for org_id, name in names.items()}
    for org_id, password in passwords.items():
        name = names[org_id]
        if len(password) < MINIMUM_PASSWORD_LENGTH:
            raise MongoSettingsError(f"{name} needs at least {MINIMUM_PASSWORD_LENGTH} characters.")
        if not _SAFE_PASSWORD.fullmatch(password):
            raise MongoSettingsError(f'{name} may only use letters, digits, "-" and "_".')
        if password in _PUBLISHED_PASSWORDS and not local_demo:
            raise MongoSettingsError(f"{name} is the published example value.")
        if password == administrator:
            raise MongoSettingsError(f"{name} must differ from the administrator's password.")
    if len(set(passwords.values())) != len(passwords):
        raise MongoSettingsError(f"{', '.join(names.values())} must all differ.")
    return passwords


@contextmanager
def _reported() -> Iterator[None]:
    """Turn any driver failure into one error whose message holds no address or password."""
    try:
        yield
    except PyMongoError as error:
        raise AlertsUnavailableError(
            f"MongoDB is unreachable or refused the operation ({type(error).__name__})."
        ) from error


def _document(alert: Alert, created_at: datetime) -> dict[str, Any]:
    """Describe an alert as it is stored."""
    return {
        "org_id": alert.org_id,
        "rule_id": alert.rule_id,
        "date": alert.day.isoformat(),
        "channel_id": alert.channel_id,
        "channel_name": alert.channel_name,
        "drop_percent": alert.drop_percent,
        "average_audience": alert.average_audience,
        "reference_audience": alert.reference_audience,
        "drop": alert.drop,
        "created_at": created_at,
    }


class AlertsAdmin:
    """Administrator access to the alert databases. The API never receives it."""

    def __init__(self, url: str, prefix: str = DEFAULT_PREFIX, timeout_ms: int = 30_000) -> None:
        """Describe the server; nothing is contacted until the first operation."""
        self._prefix = prefix
        self._client: MongoClient[dict[str, Any]] = MongoClient(
            url, serverSelectionTimeoutMS=timeout_ms, connectTimeoutMS=timeout_ms
        )

    @classmethod
    def from_env(cls, environ: Mapping[str, str]) -> "AlertsAdmin":
        """Build from MONGO_ADMIN_URL and the optional PULSE_MONGO_PREFIX."""
        url = environ.get("MONGO_ADMIN_URL")
        if not url:
            raise MongoSettingsError("MONGO_ADMIN_URL is not set (see .env.example).")
        try:
            return cls(url, prefix=environ.get("PULSE_MONGO_PREFIX") or DEFAULT_PREFIX)
        except (PyMongoError, ValueError):
            # The driver's message can repeat parts of the address, so it is not passed on.
            raise MongoSettingsError("MONGO_ADMIN_URL is not a usable MongoDB address.") from None

    def database(self, org_id: str) -> Database[dict[str, Any]]:
        """Return the database that holds this organisation's alerts."""
        return self._client[f"{self._prefix}_{org_id}"]

    def ping(self) -> None:
        """Check that the server answers and accepts the administrator."""
        with _reported():
            self._client.admin.command("ping")

    def setup(self, passwords: Mapping[str, str]) -> None:
        """Create or repair each organisation's indexes, role and account. Safe to run again."""
        with _reported():
            for org_id, password in passwords.items():
                database = self.database(org_id)
                database[ALERTS].create_index(
                    [("rule_id", ASCENDING), ("date", ASCENDING)], unique=True
                )
                database[JOURNAL].create_index([("at", ASCENDING)])
                self._save_role(database)
                self._save_user(database, password)

    def save_alerts(self, org_id: str, alerts: Sequence[Alert]) -> int:
        """Write the alerts not already there, one per rule and day; return how many."""
        if any(alert.org_id != org_id for alert in alerts):
            raise ValueError("An alert can only be written to its own organisation's database.")
        if not alerts:
            return 0
        now = datetime.now(UTC)
        writes = [
            UpdateOne(
                {"rule_id": alert.rule_id, "date": alert.day.isoformat()},
                {"$setOnInsert": _document(alert, now)},
                upsert=True,
            )
            for alert in alerts
        ]
        with _reported():
            return self.database(org_id)[ALERTS].bulk_write(writes).upserted_count

    def clear_alerts(self, org_id: str) -> None:
        """Remove the organisation's alerts; its journal stays."""
        with _reported():
            self.database(org_id)[ALERTS].delete_many({})

    def close(self) -> None:
        """Close the connections."""
        self._client.close()

    def _save_role(self, database: Database[dict[str, Any]]) -> None:
        """Define, inside this database, the only rights the application needs."""
        # A role defined in a database cannot grant anything on another one.
        privileges = [
            {"resource": {"db": database.name, "collection": ALERTS}, "actions": ["find"]},
            {
                "resource": {"db": database.name, "collection": JOURNAL},
                "actions": ["find", "insert"],
            },
        ]
        exists = database.command("rolesInfo", API_ROLE)["roles"]
        database.command(
            "updateRole" if exists else "createRole", API_ROLE, privileges=privileges, roles=[]
        )

    def _save_user(self, database: Database[dict[str, Any]], password: str) -> None:
        """Give the application account its password and that role, and nothing else."""
        exists = database.command("usersInfo", API_USER)["users"]
        database.command(
            "updateUser" if exists else "createUser",
            API_USER,
            pwd=password,
            roles=[{"role": API_ROLE, "db": database.name}],
        )
