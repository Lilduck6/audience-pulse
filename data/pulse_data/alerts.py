"""The alert condition: a day far below the four same weekdays before it."""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, timedelta

_MINUTES_PER_DAY = 1440
_REFERENCE_WEEKS = 4


@dataclass(frozen=True)
class Rule:
    """An active rule: the channel to watch and the drop that must be exceeded."""

    rule_id: str
    org_id: str
    channel_id: str
    channel_name: str
    drop_percent: int


@dataclass(frozen=True)
class Alert:
    """One day on which a rule's channel fell further than the rule allows."""

    rule_id: str
    org_id: str
    channel_id: str
    channel_name: str
    drop_percent: int
    day: date
    average_audience: int
    reference_audience: int
    drop: float


def evaluate(rule: Rule, day: date, live_minutes: Mapping[date, int]) -> Alert | None:
    """Compare a day's live minutes with the same weekday of the four weeks before."""
    reference_days = [day - timedelta(weeks=week) for week in range(1, _REFERENCE_WEEKS + 1)]
    if any(needed not in live_minutes for needed in (day, *reference_days)):
        return None
    total = sum(live_minutes[reference] for reference in reference_days)
    value = live_minutes[day]
    # Whole minutes only, so that a drop equal to the threshold is never rounded above it.
    if (total - _REFERENCE_WEEKS * value) * 100 <= rule.drop_percent * total:
        return None
    return Alert(
        rule_id=rule.rule_id,
        org_id=rule.org_id,
        channel_id=rule.channel_id,
        channel_name=rule.channel_name,
        drop_percent=rule.drop_percent,
        day=day,
        average_audience=round(value / _MINUTES_PER_DAY),
        reference_audience=round(total / (_REFERENCE_WEEKS * _MINUTES_PER_DAY)),
        drop=1 - _REFERENCE_WEEKS * value / total,
    )
