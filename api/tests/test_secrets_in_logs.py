"""A badly written database address must not put its password in a log or a traceback."""

import logging
import time
import traceback

import pytest
from alembic import command
from alembic.config import Config

from pulse_api.db import Database

# Port 1 never answers. The password and the account are invented.
_NOWHERE = "127.0.0.1:1/nothing"
_URLS = [
    # A badly escaped character, then an "@" or a space that was not escaped at all.
    f"postgresql://someone:Abc%zzSecret@{_NOWHERE}",  # pragma: allowlist secret
    f"postgresql://someone:Abc@Secret@{_NOWHERE}",  # pragma: allowlist secret
    f"postgresql://someone:Abc Secret@{_NOWHERE}",  # pragma: allowlist secret
]


@pytest.mark.parametrize("url", _URLS)
def test_the_connection_pool_logs_the_kind_of_failure_only(
    url: str, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    database = Database(url, max_size=1)
    database.open()
    try:
        deadline = time.monotonic() + 10
        while "error connecting" not in caplog.text and time.monotonic() < deadline:
            time.sleep(0.05)
    finally:
        database.close()

    assert "error connecting" in caplog.text
    assert "Error" in caplog.text
    assert "Secret" not in caplog.text


@pytest.mark.parametrize("url", _URLS)
def test_a_failed_migration_does_not_quote_the_address(url: str) -> None:
    config = Config("alembic.ini")
    config.attributes["conninfo"] = url

    with pytest.raises(Exception) as caught:
        command.upgrade(config, "head")

    printed = "".join(traceback.format_exception(caught.value))
    assert "Could not connect to PostgreSQL" in printed
    assert "Secret" not in printed
