"""Command line: `python -m pulse_data load`."""

import argparse
import os
import sys
from datetime import date

import psycopg

from pulse_data.accounts import AccountPasswordsError, passwords_from_env, seed_demo_accounts
from pulse_data.generate import DEFAULT_DAYS, DEFAULT_END
from pulse_data.load import AlreadyLoadedError, load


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
    return parser


def main(argv: list[str] | None = None) -> int:
    """Run the requested command and return the process exit code."""
    options = _parser().parse_args(argv)
    url = os.environ.get("DATABASE_URL")
    if not url:
        print("DATABASE_URL is not set (see .env.example).", file=sys.stderr)
        return 2
    try:
        passwords = passwords_from_env(os.environ)
    except AccountPasswordsError as error:
        print(error, file=sys.stderr)
        return 2
    with psycopg.connect(url, autocommit=True) as conn:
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
    return 0


if __name__ == "__main__":
    sys.exit(main())
