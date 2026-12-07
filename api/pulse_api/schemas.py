"""Shapes of the requests and responses."""

from typing import Literal

from pydantic import BaseModel, Field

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
