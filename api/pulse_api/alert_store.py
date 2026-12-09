"""The only place of the API that talks to MongoDB, always for one organisation."""

import json
import logging
import threading
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from datetime import UTC, datetime
from typing import Any

from pymongo import ASCENDING, DESCENDING, MongoClient
from pymongo.database import Database
from pymongo.errors import PyMongoError

from pulse_data.mongo import ALERTS, JOURNAL

_LOG = logging.getLogger("pulse_api")
_TIMEOUT_MS = 2000
# How long a change of rule waits for the organisation's previous one to finish.
_TURN_SECONDS = 5
# How many requests of one organisation may be at work on its alerts at once. Each holds a server
# thread: without a limit, many requests during an outage delay every organisation's pages.
_AT_ONCE = 8


class AlertStoreUnavailable(Exception):
    """The alerts of this organisation cannot be reached."""


class AlertStoreBusy(AlertStoreUnavailable):
    """Too many requests of the same organisation are already at work."""


def _report(error: str) -> None:
    """Log what happened by its kind only: driver messages can repeat the address."""
    _LOG.error(json.dumps({"event": "alerts_unavailable", "error": error}))


@contextmanager
def _reported() -> Iterator[None]:
    """Turn a driver failure, or a setting it cannot read, into AlertStoreUnavailable."""
    try:
        yield
    except (PyMongoError, ValueError) as error:
        _report(type(error).__name__)
        raise AlertStoreUnavailable from None


def _busy() -> AlertStoreBusy:
    """Log that a request was refused for lack of room, and describe the refusal."""
    _LOG.warning(json.dumps({"event": "alerts_busy"}))
    return AlertStoreBusy()


@contextmanager
def _place(places: threading.BoundedSemaphore) -> Iterator[None]:
    """Take one of the organisation's places, or refuse at once: nobody waits for one."""
    if not places.acquire(blocking=False):
        raise _busy()
    try:
        yield
    finally:
        places.release()


class OrgAlerts:
    """One organisation's alerts and history, through that organisation's own account."""

    def __init__(
        self, org_id: str, database: Database[dict[str, Any]], places: threading.BoundedSemaphore
    ) -> None:
        """Bind to one organisation: there is no way to ask for another."""
        self._org_id = org_id
        self._database = database
        self._places = places

    def alerts(self, limit: int = 100) -> list[dict[str, Any]]:
        """Return the most recent alerts, then by channel."""
        order = [("date", DESCENDING), ("channel_id", ASCENDING), ("drop_percent", ASCENDING)]
        return self._newest(ALERTS, order, limit, {"_id": 0})

    def journal(self, limit: int = 50) -> list[dict[str, Any]]:
        """Return the latest changes of rules, newest first, each with its own identifier."""
        # The identifier settles two changes made within the same millisecond.
        lines = self._newest(JOURNAL, [("at", DESCENDING), ("_id", DESCENDING)], limit, None)
        for line in lines:
            line["id"] = str(line.pop("_id"))
        return lines

    def record(
        self,
        action: str,
        actor: str,
        rule_id: str,
        channel_id: str,
        channel_name: str,
        drop_percent: int,
    ) -> None:
        """Add one line to the history; the account cannot change or remove it."""
        with _reported():
            self._database[JOURNAL].insert_one(
                {
                    "org_id": self._org_id,
                    "at": datetime.now(UTC),
                    "actor": actor,
                    "action": action,
                    "rule_id": rule_id,
                    "channel_id": channel_id,
                    "channel_name": channel_name,
                    "drop_percent": drop_percent,
                }
            )

    def _newest(
        self,
        collection: str,
        order: list[tuple[str, int]],
        limit: int,
        fields: Mapping[str, int] | None,
    ) -> list[dict[str, Any]]:
        """Read this organisation's documents of a collection."""
        # The database already belongs to the organisation; the filter is a second barrier.
        with _place(self._places), _reported():
            found = self._database[collection].find({"org_id": self._org_id}, fields)
            return list(found.sort(order).limit(limit))


class AlertStore:
    """One connection per organisation, opened the first time it is needed."""

    def __init__(self, urls: Mapping[str, str], timeout_ms: int = _TIMEOUT_MS) -> None:
        """Keep the addresses; nothing is contacted, so the API starts without MongoDB."""
        self._urls = dict(urls)
        self._timeout_ms = timeout_ms
        self._clients: dict[str, MongoClient[dict[str, Any]]] = {}
        self._turns: dict[str, threading.Lock] = {}
        self._places: dict[str, threading.BoundedSemaphore] = {}
        self._lock = threading.Lock()

    @contextmanager
    def changing(self, org_id: str) -> Iterator[OrgAlerts]:
        """Wait for the organisation's turn to change a rule, before using PostgreSQL.

        A change holds a PostgreSQL connection while its history line is written. With one
        change at a time per organisation, an outage or a stalled write can never use up the
        connections that every organisation shares.
        """
        alerts = self.for_org(org_id)
        with self._lock:
            turn = self._turns.setdefault(org_id, threading.Lock())
        # A change waiting for its turn holds a server thread too, so it takes a place.
        with _place(self._places_of(org_id)):
            if not turn.acquire(timeout=_TURN_SECONDS):
                raise _busy()
            try:
                yield alerts
            finally:
                turn.release()

    def for_org(self, org_id: str) -> OrgAlerts:
        """Give access to one organisation's data, or say it is unavailable."""
        with _reported():
            database = self._client(org_id).get_default_database()
        # Two addresses swapped in the settings must not mix the organisations.
        if not database.name.endswith(f"_{org_id}"):
            _report("WrongDatabase")
            raise AlertStoreUnavailable
        return OrgAlerts(org_id, database, self._places_of(org_id))

    def _places_of(self, org_id: str) -> threading.BoundedSemaphore:
        """Return the places of the organisation, shared by its readings and its changes."""
        with self._lock:
            if org_id not in self._places:
                self._places[org_id] = threading.BoundedSemaphore(_AT_ONCE)
            return self._places[org_id]

    def close(self) -> None:
        """Close every connection."""
        with self._lock:
            for client in self._clients.values():
                client.close()
            self._clients.clear()

    def _client(self, org_id: str) -> MongoClient[dict[str, Any]]:
        """Return the organisation's connection, creating it if needed."""
        url = self._urls.get(org_id)
        if not url:
            _report("NotConfigured")
            raise AlertStoreUnavailable
        with self._lock:
            if org_id not in self._clients:
                self._clients[org_id] = MongoClient(
                    url,
                    serverSelectionTimeoutMS=self._timeout_ms,
                    connectTimeoutMS=self._timeout_ms,
                    socketTimeoutMS=self._timeout_ms,
                    tz_aware=True,
                )
            return self._clients[org_id]
