"""Alembic environment: runs the hand-written SQL migrations over a psycopg connection."""

import os

import psycopg
from alembic import context
from sqlalchemy import create_engine, pool


def _connect(conninfo: str) -> psycopg.Connection:
    """Open the migration's connection, or fail without repeating the address."""
    try:
        return psycopg.connect(conninfo)
    except psycopg.Error as error:
        # libpq's message can quote parts of the address, the password included.
        raise RuntimeError(f"Could not connect to PostgreSQL ({type(error).__name__}).") from None


def run_migrations() -> None:
    """Apply migrations to the database given by the caller or by DATABASE_URL."""
    conninfo = context.config.attributes.get("conninfo") or os.environ.get("DATABASE_URL")
    if not conninfo:
        raise RuntimeError("DATABASE_URL is not set (see .env.example)")
    engine = create_engine(
        "postgresql+psycopg://",
        creator=lambda: _connect(conninfo),
        poolclass=pool.NullPool,
    )
    with engine.connect() as connection:
        context.configure(connection=connection)
        with context.begin_transaction():
            context.run_migrations()


run_migrations()
