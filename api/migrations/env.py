"""Alembic environment: runs the hand-written SQL migrations over a psycopg connection."""

import os

import psycopg
from alembic import context
from sqlalchemy import create_engine, pool


def run_migrations() -> None:
    """Apply migrations to the database given by the caller or by DATABASE_URL."""
    conninfo = context.config.attributes.get("conninfo") or os.environ.get("DATABASE_URL")
    if not conninfo:
        raise RuntimeError("DATABASE_URL is not set (see .env.example)")
    engine = create_engine(
        "postgresql+psycopg://",
        creator=lambda: psycopg.connect(conninfo),
        poolclass=pool.NullPool,
    )
    with engine.connect() as connection:
        context.configure(connection=connection)
        with context.begin_transaction():
            context.run_migrations()


run_migrations()
