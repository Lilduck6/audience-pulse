"""The figures of the overview, and who may see which."""

from datetime import date
from typing import Any

import psycopg
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from pulse_api import queries

META = "/api/v1/meta"
OVERVIEW = "/api/v1/overview"
Q = "from=2026-11-01&to=2026-11-02"


def _overview(client: TestClient, query: str = Q) -> Any:
    response = client.get(f"{OVERVIEW}?{query}")
    assert response.status_code == 200, response.text
    return response.json()


def _ranking(body: Any) -> list[tuple[str, int, float]]:
    return [(r["channel_id"], r["average_audience"], r["market_share"]) for r in body["ranking"]]


def test_one_channel_shows_its_indicators(client_o1: TestClient) -> None:
    body = _overview(client_o1, f"{Q}&channel=alpha")

    assert body["kpis"] == {
        "average_audience": 1500,
        "market_share": 0.3,
        "hours_viewed": 92000,
        "live_hours": 72000,
        "replay_hours": 20000,
    }
    assert [d["average_audience"] for d in body["daily"]] == [1000, 2000]
    assert (body["from"], body["to"], body["channel"]) == ("2026-11-01", "2026-11-02", "alpha")


def test_all_channels_have_no_share_and_are_ranked(client_o1: TestClient) -> None:
    body = _overview(client_o1)

    assert body["channel"] is None
    assert body["kpis"]["average_audience"] == 2500
    assert body["kpis"]["market_share"] is None
    assert body["kpis"]["hours_viewed"] == 140000
    assert body["daily"] == [
        {"date": "2026-11-01", "average_audience": 2000},
        {"date": "2026-11-02", "average_audience": 3000},
    ]
    assert _ranking(body) == [("alpha", 1500, 0.3), ("delta", 1000, 0.2)]
    assert [r["name"] for r in body["ranking"]] == ["Alpha", "Delta"]


def test_ranking_ignores_the_channel_filter(client_o1: TestClient) -> None:
    body = _overview(client_o1, f"{Q}&channel=delta")

    assert _ranking(body) == [("alpha", 1500, 0.3), ("delta", 1000, 0.2)]


def test_each_organisation_sees_only_its_own_channels(client_o2: TestClient) -> None:
    assert _ranking(_overview(client_o2)) == [("beta", 1500, 0.3)]
    assert client_o2.get(META).json()["channels"] == [{"id": "beta", "name": "Beta"}]


def test_meta_describes_the_available_data(client_o1: TestClient) -> None:
    body = client_o1.get(META).json()

    assert body["channels"] == [{"id": "alpha", "name": "Alpha"}, {"id": "delta", "name": "Delta"}]
    assert (body["first_date"], body["last_date"]) == ("2026-11-01", "2026-11-02")
    assert body["last_loaded_at"]


def test_foreign_and_unknown_channel_are_indistinguishable(client_o1: TestClient) -> None:
    answers = [client_o1.get(f"{OVERVIEW}?{Q}&channel={c}") for c in ("beta", "gamma", "nope")]

    assert [a.status_code for a in answers] == [422, 422, 422]
    assert {a.text for a in answers} == {'{"detail":"unknown_channel"}'}


def test_org_parameter_in_query_is_ignored(client_o1: TestClient) -> None:
    assert _overview(client_o1, f"{Q}&org_id=o2") == _overview(client_o1)
    assert client_o1.get(f"{META}?org_id=o2").json() == client_o1.get(META).json()


def test_pooled_connection_does_not_leak_between_organisations(
    client_o1: TestClient, client_o2: TestClient
) -> None:
    seen = [
        [r["channel_id"] for r in _overview(client)["ranking"]]
        for client in (client_o1, client_o2, client_o1)
    ]

    assert seen == [["alpha", "delta"], ["beta"], ["alpha", "delta"]]


def test_queries_filter_by_organisation_even_without_row_level_security(
    owner_conn: psycopg.Connection, dataset: None
) -> None:
    # The owner bypasses row-level security: only the filter written in the query protects here.
    period = (date(2026, 11, 1), date(2026, 11, 2))

    assert [c.channel_id for c in queries.own_channels(owner_conn, "o1")] == ["alpha", "delta"]
    rows = queries.daily_rows(owner_conn, "o1", *period)
    assert {row.channel_id for row in rows} == {"alpha", "delta"}
    assert queries.available_dates(owner_conn, "nobody") == (None, None)


def test_every_data_route_requires_a_session(data_app: FastAPI) -> None:
    public = {"/api/v1/health", "/api/v1/auth/login"}
    routes = [
        (method, path)
        for path, operations in data_app.openapi()["paths"].items()
        if path not in public
        for method in operations
    ]
    assert {("get", META), ("get", OVERVIEW)} <= set(routes)

    with TestClient(data_app) as anonymous:
        answers = {path: anonymous.request(method, path).status_code for method, path in routes}

    assert set(answers.values()) == {401}, answers


def test_a_period_wider_than_the_data_averages_the_days_present(client_o1: TestClient) -> None:
    body = _overview(client_o1, "from=2026-01-01&to=2026-12-31&channel=alpha")

    assert body["kpis"]["average_audience"] == 1500
    assert body["kpis"]["market_share"] == 0.3


def test_a_period_without_data_is_empty_not_an_error(client_o1: TestClient) -> None:
    body = _overview(client_o1, "from=2020-01-01&to=2020-01-31")

    assert (body["kpis"], body["daily"], body["ranking"]) == (None, [], [])


def test_an_empty_database_answers_with_nulls(
    owner_conn: psycopg.Connection, client_o1: TestClient
) -> None:
    owner_conn.execute("truncate gold.daily_channel, gold.daily_market, gold.load_batch")

    meta = client_o1.get(META).json()
    body = _overview(client_o1, "")

    assert (meta["first_date"], meta["last_date"], meta["last_loaded_at"]) == (None, None, None)
    assert (body["from"], body["to"], body["kpis"]) == (None, None, None)


def test_without_bounds_the_last_28_available_days_are_used(client_o1: TestClient) -> None:
    body = _overview(client_o1, "")

    assert (body["from"], body["to"]) == ("2026-10-06", "2026-11-02")


@pytest.mark.parametrize(
    ("query", "expected"),
    [
        ("from=2026-11-01", ("2026-11-01", "2026-11-28")),
        ("to=2026-11-02", ("2026-10-06", "2026-11-02")),
        ("to=0001-01-05", ("0001-01-01", "0001-01-05")),
        ("from=9999-12-30", ("9999-12-30", "9999-12-31")),
    ],
)
def test_a_single_bound_completes_to_28_days_without_overflow(
    client_o1: TestClient, query: str, expected: tuple[str, str]
) -> None:
    body = _overview(client_o1, query)

    assert (body["from"], body["to"]) == expected


@pytest.mark.parametrize(
    "query",
    [
        "from=2026-11-02&to=2026-11-01",
        "from=2026-13-45",
        "to=99999999999999999999",
        "channel=alpha' or 1=1--",
        "channel=%00",
        "channel=" + "a" * 100,
        "channel=",
    ],
)
def test_invalid_parameters_are_refused(client_o1: TestClient, query: str) -> None:
    assert client_o1.get(f"{OVERVIEW}?{query}").status_code == 422


def test_ranking_is_ordered_by_audience_not_by_catalogue_order(
    owner_conn: psycopg.Connection, client_o1: TestClient
) -> None:
    owner_conn.execute(
        "update gold.daily_channel set live_minutes = 5760000 where channel_id = 'delta'"
    )

    assert [r["channel_id"] for r in _overview(client_o1)["ranking"]] == ["delta", "alpha"]


def test_share_divides_the_period_totals_not_an_average_of_daily_shares(
    owner_conn: psycopg.Connection, client_o1: TestClient
) -> None:
    # A bigger market on the second day: 4 320 000 of 17 280 000 minutes is a quarter,
    # whereas the mean of the two daily shares would be about 0.243.
    owner_conn.execute(
        "update gold.daily_market set live_minutes = 10080000 where air_date = '2026-11-02'"
    )

    assert _overview(client_o1, f"{Q}&channel=alpha")["kpis"]["market_share"] == 0.25


def test_figures_are_rounded_and_the_hours_on_screen_add_up(
    owner_conn: psycopg.Connection, client_o1: TestClient
) -> None:
    owner_conn.execute(
        "update gold.daily_channel set live_minutes = live_minutes + 2020,"
        " replay_minutes = replay_minutes + 40"
        " where channel_id = 'alpha' and air_date = '2026-11-01'"
    )

    kpis = _overview(client_o1, f"{Q}&channel=alpha")["kpis"]

    assert kpis["average_audience"] == 1501
    # Rounding the raw total would give 92034, one less than the two parts shown.
    assert (kpis["live_hours"], kpis["replay_hours"], kpis["hours_viewed"]) == (72034, 20001, 92035)
