"""Command line of `python -m pulse_data`: `load`, `advance` and `setup-alerts`."""

import argparse
import os
import sys
from datetime import date

import psycopg

from pulse_data.accounts import AccountPasswordsError, passwords_from_env, seed_demo_accounts
from pulse_data.advance import AdvanceError, add_days, evaluate_pending, parse_incident
from pulse_data.generate import DEFAULT_DAYS, DEFAULT_END
from pulse_data.load import AlreadyLoadedError, load
from pulse_data.mongo import (
    AlertsAdmin,
    AlertsUnavailableError,
    MongoSettingsError,
    mongo_passwords_from_env,
)
from pulse_data.tenants import ORGANISATIONS


def _parser() -> argparse.ArgumentParser:
    """Describe the commands and options."""
    parser = argparse.ArgumentParser(prog="pulse_data")
    commands = parser.add_subparsers(dest="command", required=True)
    load_command = commands.add_parser("load", help="load the fictional data")
    load_command.add_argument("--days", type=int, default=DEFAULT_DAYS)
    load_command.add_argument("--end", type=date.fromisoformat, default=DEFAULT_END)
    existing = load_command.add_mutually_exclusive_group()
    existing.add_argument("--reset", action="store_true", help="replace existing data")
    existing.add_argument("--if-empty", action="store_true", help="do nothing if data exists")
    commands.add_parser("setup-alerts", help="prepare the MongoDB databases and accounts")
    advance_command = commands.add_parser("advance", help="add new days and evaluate alert rules")
    advance_command.add_argument("--to", type=date.fromisoformat, required=True)
    advance_command.add_argument(
        "--incident",
        action="append",
        default=[],
        metavar="CHANNEL:DATE:PERCENT",
        help="simulate a fall in one channel's audience on one of the new days",
    )
    return parser


def _setup_alerts() -> int:
    """Prepare one MongoDB database and account per organisation."""
    try:
        passwords = mongo_passwords_from_env(os.environ)
        admin = AlertsAdmin.from_env(os.environ)
    except MongoSettingsError as error:
        print(error, file=sys.stderr)
        return 2
    try:
        admin.setup(passwords)
    except AlertsUnavailableError as error:
        print(error, file=sys.stderr)
        return 1
    finally:
        admin.close()
    print(f"Alert databases are ready: {', '.join(passwords)}.")
    return 0


def _database_url() -> str | None:
    """Return the PostgreSQL address, or say that it is missing."""
    url = os.environ.get("DATABASE_URL")
    if not url:
        print("DATABASE_URL is not set (see .env.example).", file=sys.stderr)
    return url


def _connect(url: str) -> psycopg.Connection | None:
    """Open the owner connection, or say that it failed without repeating the address."""
    try:
        return psycopg.connect(url, autocommit=True)
    except psycopg.Error as error:
        # libpq's message can quote parts of the address, the password included.
        print(f"Could not connect to PostgreSQL ({type(error).__name__}).", file=sys.stderr)
        return None


def _load(options: argparse.Namespace) -> int:
    """Load the fictional data; with --reset, also remove the alerts it had raised."""
    url = _database_url()
    if not url:
        return 2
    try:
        passwords = passwords_from_env(os.environ)
        store = AlertsAdmin.from_env(os.environ) if options.reset else None
    except (AccountPasswordsError, MongoSettingsError) as error:
        print(error, file=sys.stderr)
        return 2
    try:
        if store:
            # Checked first: old alerts must not outlive the data that raised them.
            try:
                store.ping()
            except AlertsUnavailableError as error:
                print(f"{error} Nothing was changed.", file=sys.stderr)
                return 1
        return _fill(url, options, passwords, store)
    finally:
        if store:
            store.close()


def _fill(
    url: str,
    options: argparse.Namespace,
    passwords: dict[str, str],
    store: AlertsAdmin | None,
) -> int:
    """Write the data and accounts to PostgreSQL, then clear the alerts if there is a store."""
    connection = _connect(url)
    if connection is None:
        return 1
    with connection as conn:
        try:
            count = load(conn, end=options.end, days=options.days, reset=options.reset)
            print(f"Loaded {count} broadcasts over {options.days} days ending {options.end}.")
        except AlreadyLoadedError:
            if not options.if_empty:
                print("Data is already loaded. Use --reset to replace it.", file=sys.stderr)
                return 1
            print("Data already loaded, nothing to do.")
        if passwords:
            seed_demo_accounts(conn, passwords)
            print("Demonstration accounts are ready.")
    if store:
        try:
            for organisation in ORGANISATIONS:
                store.clear_alerts(organisation.org_id)
        except AlertsUnavailableError as error:
            print(f"{error} Old alerts remain. Run the same command again.", file=sys.stderr)
            return 1
    return 0


def _advance(options: argparse.Namespace) -> int:
    """Add the missing days up to --to, then write the alerts they raise."""
    url = _database_url()
    if not url:
        return 2
    # Settings and incidents are checked before any day is added.
    try:
        incidents = [parse_incident(text) for text in options.incident]
        store = AlertsAdmin.from_env(os.environ)
    except (AdvanceError, MongoSettingsError) as error:
        print(error, file=sys.stderr)
        return 2
    try:
        connection = _connect(url)
        if connection is None:
            return 1
        with connection as conn:
            added = add_days(conn, options.to, incidents)
            print(f"Added {added} day{'' if added == 1 else 's'}, up to {options.to}.")
            print(f"New alerts: {evaluate_pending(conn, store)}.")
    except AdvanceError as error:
        print(error, file=sys.stderr)
        return 2
    except AlertsUnavailableError as error:
        print(f"{error} Run the same command again once MongoDB is back.", file=sys.stderr)
        return 1
    finally:
        store.close()
    return 0


def main(argv: list[str] | None = None) -> int:
    """Run the requested command and return the process exit code."""
    options = _parser().parse_args(argv)
    # Each command checks only the settings it needs.
    if options.command == "setup-alerts":
        return _setup_alerts()
    if options.command == "advance":
        return _advance(options)
    return _load(options)


if __name__ == "__main__":
    sys.exit(main())
