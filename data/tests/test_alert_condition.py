"""The alert condition: a day far below the four same weekdays before it."""

from datetime import date, timedelta

from pulse_data.alerts import Alert, Rule, evaluate

RULE = Rule("r1", "o1", "alpha", "Alpha", 25)
DAY = date(2026, 12, 1)
# 1 440 000 live minutes in a day is an average audience of 1 000 people.
REFERENCE = {DAY - timedelta(weeks=week): 1_440_000 for week in (1, 2, 3, 4)}


def test_a_drop_above_the_threshold_raises_an_alert() -> None:
    alert = evaluate(RULE, DAY, {**REFERENCE, DAY: 864_000})

    assert alert == Alert("r1", "o1", "alpha", "Alpha", 25, DAY, 600, 1000, 0.4)


def test_a_drop_equal_to_the_threshold_raises_nothing() -> None:
    assert evaluate(RULE, DAY, {**REFERENCE, DAY: 1_080_000}) is None
    assert evaluate(RULE, DAY, {**REFERENCE, DAY: 1_079_999}) is not None


def test_three_reference_days_are_not_enough() -> None:
    minutes = {**REFERENCE, DAY: 0}
    del minutes[DAY - timedelta(weeks=4)]

    assert evaluate(RULE, DAY, minutes) is None


def test_a_day_without_data_raises_nothing() -> None:
    assert evaluate(RULE, DAY, REFERENCE) is None


def test_only_the_four_same_weekdays_count() -> None:
    others = {DAY - timedelta(days=offset): 99_000_000 for offset in range(1, 7)}

    alert = evaluate(RULE, DAY, {**REFERENCE, **others, DAY: 864_000})

    assert alert is not None
    assert alert.reference_audience == 1000


def test_a_reference_of_zero_raises_nothing() -> None:
    nothing = dict.fromkeys(REFERENCE, 0)

    assert evaluate(RULE, DAY, {**nothing, DAY: 0}) is None


def test_a_rise_raises_nothing() -> None:
    assert evaluate(RULE, DAY, {**REFERENCE, DAY: 2_000_000}) is None
