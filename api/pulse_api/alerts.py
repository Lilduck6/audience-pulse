"""Alerts, rules and their history, always for the signed-in user's organisation.

A change of rule and its history line succeed together: the line is written in MongoDB
before PostgreSQL commits, so a failure to write it cancels the change. The opposite case,
a commit failing after the line is written, leaves a line for a change that did not happen.
"""

from contextlib import AbstractContextManager
from uuid import UUID

import psycopg
from fastapi import APIRouter, HTTPException, Request

from pulse_api import alert_queries, queries
from pulse_api.alert_queries import RuleRow
from pulse_api.alert_store import AlertStore, OrgAlerts
from pulse_api.auth import AdminUser, AdminWriter, CurrentUser, SignedIn
from pulse_api.db import Database
from pulse_api.schemas import Alert, JournalEntry, Rule, RuleChange, RuleCreate

router = APIRouter(prefix="/api/v1", tags=["alerts"])


def _store(request: Request, user: CurrentUser) -> OrgAlerts:
    """The alert data of the user's organisation, taken from the session."""
    store: AlertStore = request.app.state.alerts
    return store.for_org(user.org_id)


def _rule(row: RuleRow) -> Rule:
    """Describe a rule as the page receives it."""
    return Rule(
        id=row.rule_id,
        channel_id=row.channel_id,
        channel_name=row.channel_name,
        drop_percent=row.drop_percent,
        active=row.active,
    )


def _changing(request: Request, user: CurrentUser) -> AbstractContextManager[OrgAlerts]:
    """Reserve the organisation's history before touching a rule."""
    store: AlertStore = request.app.state.alerts
    return store.changing(user.org_id)


def _record(history: OrgAlerts, user: CurrentUser, action: str, row: RuleRow) -> None:
    """Write who did what to which rule."""
    history.record(
        action, user.email, row.rule_id, row.channel_id, row.channel_name, row.drop_percent
    )


def _locked(conn: psycopg.Connection, org_id: str, rule_id: UUID) -> RuleRow:
    """Hold a rule of the organisation, or answer 404."""
    row = alert_queries.locked_rule(conn, org_id, rule_id)
    if row is None:
        # Another organisation's rule and a rule that does not exist answer alike.
        raise HTTPException(404, "unknown_rule")
    return row


@router.get("/alerts")
def list_alerts(request: Request, user: SignedIn) -> list[Alert]:
    """The most recent alerts of the organisation."""
    return [Alert.model_validate(document) for document in _store(request, user).alerts()]


@router.get("/alert-journal")
def list_journal(request: Request, user: AdminUser) -> list[JournalEntry]:
    """The latest changes of the organisation's rules."""
    return [JournalEntry.model_validate(line) for line in _store(request, user).journal()]


@router.get("/alert-rules")
def list_rules(request: Request, user: AdminUser) -> list[Rule]:
    """The organisation's rules."""
    database: Database = request.app.state.database
    with database.org_transaction(user.org_id) as conn:
        return [_rule(row) for row in alert_queries.rules(conn, user.org_id)]


@router.post("/alert-rules", status_code=201)
def create_rule(body: RuleCreate, request: Request, user: AdminWriter) -> Rule:
    """Create an active rule on one of the organisation's channels."""
    database: Database = request.app.state.database
    with _changing(request, user) as history, database.org_transaction(user.org_id) as conn:
        names = {c.channel_id: c.name for c in queries.own_channels(conn, user.org_id)}
        if body.channel not in names:
            raise HTTPException(422, "unknown_channel")
        rule_id = alert_queries.create_rule(conn, user.org_id, body.channel, body.drop_percent)
        if rule_id is None:
            raise HTTPException(409, "duplicate_rule")
        row = RuleRow(rule_id, body.channel, names[body.channel], body.drop_percent, True)
        _record(history, user, "created", row)
    return _rule(row)


@router.patch("/alert-rules/{rule_id}")
def change_rule(rule_id: UUID, body: RuleChange, request: Request, user: AdminWriter) -> Rule:
    """Activate or deactivate a rule; asking for its current state changes nothing."""
    database: Database = request.app.state.database
    with _changing(request, user) as history, database.org_transaction(user.org_id) as conn:
        row = _locked(conn, user.org_id, rule_id)
        if row.active != body.active:
            alert_queries.set_active(conn, user.org_id, rule_id, body.active)
            _record(history, user, "activated" if body.active else "deactivated", row)
    return _rule(row).model_copy(update={"active": body.active})


@router.delete("/alert-rules/{rule_id}", status_code=204)
def delete_rule(rule_id: UUID, request: Request, user: AdminWriter) -> None:
    """Delete a rule. The alerts it raised and its history stay."""
    database: Database = request.app.state.database
    with _changing(request, user) as history, database.org_transaction(user.org_id) as conn:
        row = _locked(conn, user.org_id, rule_id)
        alert_queries.delete_rule(conn, user.org_id, rule_id)
        _record(history, user, "deleted", row)
