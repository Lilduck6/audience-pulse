"""SQL of the alert rules, filtered by organisation on top of row-level security."""

from dataclasses import dataclass
from uuid import UUID

import psycopg


@dataclass(frozen=True)
class RuleRow:
    """A rule and the name of the channel it watches."""

    rule_id: str
    channel_id: str
    channel_name: str
    drop_percent: int
    active: bool


_SELECT = (
    "select r.rule_id::text, r.channel_id, c.name, r.drop_percent, r.active"
    " from app.alert_rule r"
    " join gold.channel c on c.channel_id = r.channel_id and c.org_id = r.org_id"
    " where r.org_id = %s"
)


def rules(conn: psycopg.Connection, org_id: str) -> list[RuleRow]:
    """Return the organisation's rules, in channel order then threshold."""
    rows = conn.execute(_SELECT + " order by c.sort_order, r.drop_percent", (org_id,)).fetchall()
    return [RuleRow(*row) for row in rows]


def locked_rule(conn: psycopg.Connection, org_id: str, rule_id: UUID) -> RuleRow | None:
    """Return one of the organisation's rules, held until the transaction ends."""
    row = conn.execute(
        _SELECT + " and r.rule_id = %s for update of r", (org_id, rule_id)
    ).fetchone()
    return RuleRow(*row) if row else None


def create_rule(
    conn: psycopg.Connection, org_id: str, channel_id: str, drop_percent: int
) -> str | None:
    """Create an active rule and return its identifier, or None if it already exists."""
    row = conn.execute(
        "insert into app.alert_rule (org_id, channel_id, drop_percent) values (%s, %s, %s)"
        " on conflict do nothing returning rule_id::text",
        (org_id, channel_id, drop_percent),
    ).fetchone()
    return str(row[0]) if row else None


def set_active(conn: psycopg.Connection, org_id: str, rule_id: UUID, active: bool) -> None:
    """Activate or deactivate one of the organisation's rules."""
    conn.execute(
        "update app.alert_rule set active = %s where org_id = %s and rule_id = %s",
        (active, org_id, rule_id),
    )


def delete_rule(conn: psycopg.Connection, org_id: str, rule_id: UUID) -> None:
    """Delete one of the organisation's rules. Alerts already raised are kept."""
    conn.execute("delete from app.alert_rule where org_id = %s and rule_id = %s", (org_id, rule_id))
