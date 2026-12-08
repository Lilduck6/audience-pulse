"""Which database the test suite is allowed to touch."""

from collections.abc import Mapping

from psycopg.conninfo import conninfo_to_dict
from pymongo.uri_parser import parse_uri

_LOCAL_MONGO_HOSTS = {"localhost", "127.0.0.1", "::1"}


def check_mongo_server(url: str, environ: Mapping[str, str]) -> None:
    """Refuse to run the tests against a MongoDB server that is not local or CI's own.

    The tests create and delete accounts and databases on the server.
    """
    hosts: set[str] = set()
    # A "mongodb+srv" address names its real servers only after a DNS lookup: refused unread.
    if url.startswith("mongodb://"):
        hosts = {host for host, _port in parse_uri(url)["nodelist"]}
    if hosts and hosts <= _LOCAL_MONGO_HOSTS:
        return
    if environ.get("CI") == "true" and hosts == {"mongo"}:
        return
    raise RuntimeError("Refusing to run the tests: the MongoDB server is not local")


def app_password_for(conninfo: str, environ: Mapping[str, str]) -> str:
    """Return the application role's password for tests, or refuse to run.

    The tests set this password on the whole server, so they only run against a local
    server or the throwaway CI database, and never choose the password themselves.
    """
    host = str(conninfo_to_dict(conninfo).get("host") or environ.get("PGHOST", ""))
    local = host.strip("[]") in {"", "localhost", "127.0.0.1", "::1"}
    if not local and not (environ.get("CI") == "true" and host == "db"):
        raise RuntimeError(f"Refusing to run the tests: database host {host!r} is not local")
    password = environ.get("PULSE_APP_PASSWORD")
    if not password:
        raise RuntimeError(
            "PULSE_APP_PASSWORD is not set: give it the password of the application's database"
            " role before running the tests (the local value is in .env.example)."
        )
    return password
