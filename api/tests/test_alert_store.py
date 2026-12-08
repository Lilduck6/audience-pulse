"""The module through which the API reads and writes one organisation's alerts."""

import logging
from collections.abc import Iterator
from datetime import UTC, datetime
from typing import Any

import pytest

from pulse_api.alert_store import AlertStore, AlertStoreUnavailable
from pulse_api.config import Settings
from pulse_data.mongo import ALERTS, JOURNAL, AlertsAdmin


@pytest.fixture
def store(mongo_clean: AlertsAdmin, mongo_urls: dict[str, str]) -> Iterator[AlertStore]:
    """Access for the two organisations of the API tests."""
    opened = AlertStore({org_id: mongo_urls[org_id] for org_id in ("o1", "o2")})
    yield opened
    opened.close()


def _alert(org_id: str, day: str = "2026-12-01", channel_id: str = "alpha") -> dict[str, Any]:
    return {
        "org_id": org_id,
        "rule_id": f"rule-{channel_id}",
        "date": day,
        "channel_id": channel_id,
        "channel_name": channel_id.title(),
        "drop_percent": 25,
        "average_audience": 600,
        "reference_audience": 1000,
        "drop": 0.4,
        "created_at": datetime.now(UTC),
    }


def _entry(org_id: str) -> dict[str, Any]:
    return {"org_id": org_id, "at": datetime.now(UTC), "action": "created"}


def test_a_foreign_document_planted_in_my_database_is_not_returned(
    store: AlertStore, mongo_clean: AlertsAdmin
) -> None:
    mongo_clean.database("o1")[ALERTS].insert_one(_alert("o2"))
    mongo_clean.database("o1")[JOURNAL].insert_one(_entry("o2"))

    assert store.for_org("o1").alerts() == []
    assert store.for_org("o1").journal() == []


def test_each_organisation_reads_its_own_database(
    store: AlertStore, mongo_clean: AlertsAdmin
) -> None:
    mongo_clean.database("o1")[ALERTS].insert_one(_alert("o1", channel_id="alpha"))
    mongo_clean.database("o2")[ALERTS].insert_one(_alert("o2", channel_id="beta"))

    assert [a["channel_id"] for a in store.for_org("o1").alerts()] == ["alpha"]
    assert [a["channel_id"] for a in store.for_org("o2").alerts()] == ["beta"]


def test_alerts_come_most_recent_first_then_by_channel(
    store: AlertStore, mongo_clean: AlertsAdmin
) -> None:
    for day, channel_id in [("2026-12-01", "delta"), ("2026-12-02", "delta"),
                            ("2026-12-01", "alpha")]:  # fmt: skip
        mongo_clean.database("o1")[ALERTS].insert_one(_alert("o1", day, channel_id))

    found = [(a["date"], a["channel_id"]) for a in store.for_org("o1").alerts()]

    assert found == [("2026-12-02", "delta"), ("2026-12-01", "alpha"), ("2026-12-01", "delta")]
    assert len(store.for_org("o1").alerts(limit=2)) == 2


def test_record_adds_the_organisation_and_the_time(
    store: AlertStore, mongo_clean: AlertsAdmin
) -> None:
    mine = store.for_org("o1")
    mine.record("created", "admin@o1.example", "r1", "alpha", "Alpha", 25)
    mine.record("deleted", "admin@o1.example", "r1", "alpha", "Alpha", 25)

    [latest, first] = mine.journal()

    assert (first["action"], latest["action"]) == ("created", "deleted")
    assert first["org_id"] == "o1"
    assert (first["actor"], first["rule_id"]) == ("admin@o1.example", "r1")
    assert (first["channel_id"], first["channel_name"], first["drop_percent"]) == (
        "alpha",
        "Alpha",
        25,
    )
    # Without a time zone, a browser would read the time as its own local time.
    assert first["at"].tzinfo is not None
    assert len(mine.journal(limit=1)) == 1


def test_an_organisation_without_settings_gets_nothing(store: AlertStore) -> None:
    with pytest.raises(AlertStoreUnavailable):
        store.for_org("o3")


def test_settings_pointing_at_another_organisations_database_are_refused(
    mongo_urls: dict[str, str],
) -> None:
    swapped = AlertStore({"o1": mongo_urls["o2"]})

    with pytest.raises(AlertStoreUnavailable):
        swapped.for_org("o1")
    swapped.close()


def test_unreachable_or_malformed_address_is_reported(caplog: pytest.LogCaptureFixture) -> None:
    # Where nothing listens, with an invented password.
    nowhere = "127.0.0.1:1/pulse_test_o1"
    unanswered = f"mongodb://pulse_api:InventedSecret@{nowhere}"  # pragma: allowlist secret
    broken = AlertStore({"o1": unanswered, "o2": "not-a-url"}, timeout_ms=300)

    with caplog.at_level(logging.ERROR, logger="pulse_api"):
        with pytest.raises(AlertStoreUnavailable):
            broken.for_org("o1").alerts()
        with pytest.raises(AlertStoreUnavailable):
            broken.for_org("o2").alerts()
    broken.close()

    assert "alerts_unavailable" in caplog.text
    assert "InventedSecret" not in caplog.text
    assert "127.0.0.1" not in caplog.text


def test_settings_hold_one_address_per_organisation() -> None:
    settings = Settings.from_env(
        {
            "API_DATABASE_URL": "postgresql://example",
            "API_MONGO_URL_BOREAL": "mongodb://example/pulse_boreal",
            "API_MONGO_URL_SEXTANT": "",
        }
    )

    assert settings.mongo_urls == {"boreal": "mongodb://example/pulse_boreal"}
    assert Settings(database_url="postgresql://example").mongo_urls == {}
