"""Shapes of the requests and responses."""

import datetime as dt
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictInt

Role = Literal["admin", "analyst"]


class LoginRequest(BaseModel):
    """Sign-in form. Lengths are bounded so that hashing cannot be used to exhaust the server."""

    email: str = Field(min_length=1, max_length=254, pattern=r"^[^\x00]+$")
    password: str = Field(min_length=1, max_length=128)


class OrganisationInfo(BaseModel):
    """The organisation of the signed-in user."""

    id: str
    name: str


class SessionInfo(BaseModel):
    """Who is signed in."""

    email: str
    role: Role
    organisation: OrganisationInfo
    csrf_token: str


class ChannelInfo(BaseModel):
    """A channel the organisation may select."""

    id: str
    name: str


class Meta(BaseModel):
    """What the filters can offer. Dates are null while no data is loaded."""

    channels: list[ChannelInfo]
    first_date: dt.date | None
    last_date: dt.date | None
    last_loaded_at: dt.datetime | None


class Kpis(BaseModel):
    """The indicators of a period."""

    average_audience: int
    market_share: float | None
    hours_viewed: int
    live_hours: int
    replay_hours: int


class DailyPoint(BaseModel):
    """The average audience of one day."""

    date: dt.date
    average_audience: int


class RankingEntry(BaseModel):
    """One channel in the ranking."""

    channel_id: str
    name: str
    average_audience: int
    market_share: float | None


class Alert(BaseModel):
    """A day on which a channel fell further than one of the rules allows."""

    rule_id: str
    date: dt.date
    channel_id: str
    channel_name: str
    drop_percent: int
    average_audience: int
    reference_audience: int
    drop: float


class Rule(BaseModel):
    """An alert rule."""

    id: str
    channel_id: str
    channel_name: str
    drop_percent: int
    active: bool


class RuleCreate(BaseModel):
    """A new rule. The organisation is never part of it: it comes from the session."""

    model_config = ConfigDict(extra="forbid")

    # A NUL character cannot be sent to PostgreSQL.
    channel: str = Field(min_length=1, max_length=64, pattern=r"^[^\x00]+$")
    drop_percent: StrictInt = Field(ge=1, le=90)


class RuleChange(BaseModel):
    """The only thing that can change in a rule."""

    model_config = ConfigDict(extra="forbid")

    active: StrictBool


class JournalEntry(BaseModel):
    """One change made to a rule."""

    id: str
    at: dt.datetime
    actor: str
    action: Literal["created", "activated", "deactivated", "deleted"]
    channel_id: str
    channel_name: str
    drop_percent: int


class Overview(BaseModel):
    """The overview screen. `from` and `to` are null only while no data is loaded."""

    from_: dt.date | None = Field(serialization_alias="from")
    to: dt.date | None
    channel: str | None
    kpis: Kpis | None
    daily: list[DailyPoint]
    ranking: list[RankingEntry]
