"""Access to PostgreSQL through a small connection pool."""

import logging
from collections.abc import Iterator
from contextlib import contextmanager

import psycopg
from psycopg_pool import ConnectionPool

_TIMEOUT_SECONDS = 3


def _name_failures_only(record: logging.LogRecord) -> bool:
    """Keep the pool's log line, naming each failure by its kind only.

    With a badly written address, the driver's message holds part of the password.
    """
    if isinstance(record.args, tuple):
        record.args = tuple(
            type(value).__name__ if isinstance(value, BaseException) else value
            for value in record.args
        )
    return True


logging.getLogger("psycopg.pool").addFilter(_name_failures_only)


class Database:
    """The only door to the database: every use is one transaction."""

    def __init__(self, url: str, max_size: int) -> None:
        """Prepare the pool without connecting yet."""
        self._pool: ConnectionPool[psycopg.Connection] = ConnectionPool(
            url,
            min_size=1,
            max_size=max_size,
            timeout=_TIMEOUT_SECONDS,
            kwargs={"connect_timeout": _TIMEOUT_SECONDS},
            check=ConnectionPool.check_connection,
            open=False,
        )

    def open(self) -> None:
        """Start the pool; do not wait, so the API starts even if the database is down."""
        self._pool.open(wait=False)

    def close(self) -> None:
        """Close every connection."""
        self._pool.close()

    @contextmanager
    def transaction(self) -> Iterator[psycopg.Connection]:
        """A connection whose work is committed on success and rolled back on error.

        No organisation is set: row-level security hides every organisation's data.
        """
        with self._pool.connection() as conn:
            yield conn

    @contextmanager
    def org_transaction(self, org_id: str) -> Iterator[psycopg.Connection]:
        """A transaction that sees one organisation, and only until it ends."""
        with self.transaction() as conn:
            conn.execute("select set_config('app.org_id', %s, true)", (org_id,))
            yield conn
