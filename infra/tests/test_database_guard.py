"""The test suite must never reset a role password on a server that is not a throwaway one."""

import pytest
from infra.database_guard import LOCAL_APP_PASSWORD, app_password_for

REMOTE = "postgresql://owner@db.example.com:5432/pulse"


@pytest.mark.parametrize("host", ["127.0.0.1", "localhost", "[::1]"])
def test_a_local_server_may_use_the_local_default(host: str) -> None:
    assert app_password_for(f"postgresql://owner@{host}:5432/pulse", {}) == LOCAL_APP_PASSWORD


def test_a_local_server_uses_the_given_password() -> None:
    environ = {"PULSE_APP_PASSWORD": "chosen"}  # pragma: allowlist secret
    assert app_password_for("postgresql://owner@localhost/pulse", environ) == "chosen"


@pytest.mark.parametrize(
    "environ",
    [{}, {"PULSE_APP_PASSWORD": "chosen"}, {"CI": "true"}],  # pragma: allowlist secret
)
def test_a_remote_server_is_refused(environ: dict[str, str]) -> None:
    with pytest.raises(RuntimeError, match="not local"):
        app_password_for(REMOTE, environ)


def test_a_remote_server_hidden_in_pghost_is_refused() -> None:
    with pytest.raises(RuntimeError, match="not local"):
        app_password_for("dbname=pulse", {"PGHOST": "db.example.com"})


def test_a_ci_database_with_its_own_password_is_accepted() -> None:
    environ = {"CI": "true", "PULSE_APP_PASSWORD": "chosen"}  # pragma: allowlist secret
    assert app_password_for("postgresql://owner@db:5432/pulse", environ) == "chosen"
