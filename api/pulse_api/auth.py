"""Sign-in, server-side sessions and the checks other routes depend on."""

import hmac
from dataclasses import dataclass
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response

from pulse_api.config import Settings
from pulse_api.db import Database
from pulse_api.schemas import LoginRequest, OrganisationInfo, Role, SessionInfo
from pulse_api.security import new_token, token_digest, verify_password

_MAX_FAILURES = 5
_WINDOW_MINUTES = 15

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


@dataclass(frozen=True)
class CurrentUser:
    """The signed-in user, as read from the server-side session."""

    user_id: int
    org_id: str
    email: str
    role: Role
    csrf_token: str


def _cookie_name(settings: Settings) -> str:
    """Name the session cookie.

    With the `__Host-` prefix a browser accepts it only if it is Secure, on `/` and bound to this
    host alone, so a sibling subdomain cannot plant one. The prefix needs HTTPS.
    """
    return "__Host-pulse_session" if settings.cookie_secure else "pulse_session"


def _holds_token(sent: str, user: CurrentUser) -> bool:
    """Compare a token sent by a page with the session's, in constant time."""
    return hmac.compare_digest(sent.encode(), user.csrf_token.encode())


def session_user(request: Request) -> CurrentUser:
    """Resolve the session cookie, or answer 401."""
    database: Database = request.app.state.database
    token = request.cookies.get(_cookie_name(request.app.state.settings))
    row = None
    if token:
        with database.transaction() as conn:
            row = conn.execute(
                "select u.user_id, u.org_id, u.email, u.role, s.csrf_token"
                " from app.session s join app.user_account u using (user_id)"
                " where s.token_hash = %s and s.expires_at > now()",
                (token_digest(token),),
            ).fetchone()
    if row is None:
        raise HTTPException(401, "not_authenticated")
    return CurrentUser(*row)


def current_user(request: Request) -> CurrentUser:
    """The signed-in user, unless the page asking holds another session's token.

    A browser keeps one cookie: once another tab signs in, an open page would show the new
    account's figures under the previous name. A page says which session it holds with its CSRF
    token. The header can only get a request refused: it never chooses what is read.
    """
    user = session_user(request)
    sent = request.headers.get("x-csrf-token")
    if request.method == "GET" and sent is not None and not _holds_token(sent, user):
        raise HTTPException(409, "session_changed")
    return user


SignedIn = Annotated[CurrentUser, Depends(current_user)]


def require_csrf(request: Request, user: SignedIn) -> CurrentUser:
    """For every route that changes something: the page must prove it holds the CSRF token."""
    if not _holds_token(request.headers.get("x-csrf-token", ""), user):
        raise HTTPException(403, "bad_csrf")
    return user


def require_admin(user: SignedIn) -> CurrentUser:
    """For routes of the rules and their history: the role is checked on the server."""
    if user.role != "admin":
        raise HTTPException(403, "forbidden")
    return user


AdminUser = Annotated[CurrentUser, Depends(require_admin)]


def require_admin_write(request: Request, user: AdminUser) -> CurrentUser:
    """For routes that change a rule: an administrator, with the CSRF token."""
    return require_csrf(request, user)


AdminWriter = Annotated[CurrentUser, Depends(require_admin_write)]


def _session_info(database: Database, user: CurrentUser) -> SessionInfo:
    """Describe the user, reading the organisation's name as that organisation."""
    with database.org_transaction(user.org_id) as conn:
        row = conn.execute(
            "select name from gold.organisation where org_id = %s", (user.org_id,)
        ).fetchone()
    assert row is not None, "every account belongs to an organisation"
    return SessionInfo(
        email=user.email,
        role=user.role,
        organisation=OrganisationInfo(id=user.org_id, name=row[0]),
        csrf_token=user.csrf_token,
    )


def _register_attempt(database: Database, email: str, client_ip: str) -> int:
    """Count this attempt before checking the password, or answer 429.

    The attempt is recorded and committed first, so parallel guesses cannot all read a low count.
    """
    with database.transaction() as conn:
        conn.execute(
            "delete from app.login_failure where failed_at < now() - make_interval(mins => %s)",
            (_WINDOW_MINUTES,),
        )
        inserted = conn.execute(
            "insert into app.login_failure (email, client_ip) values (%s, %s) returning attempt_id",
            (email, client_ip),
        ).fetchone()
    assert inserted is not None
    with database.transaction() as conn:
        counted = conn.execute(
            "select count(*) from app.login_failure where email = %s and client_ip = %s",
            (email, client_ip),
        ).fetchone()
        assert counted is not None
        blocked = counted[0] > _MAX_FAILURES
        if blocked:
            # A refused attempt must not extend the block.
            conn.execute("delete from app.login_failure where attempt_id = %s", (inserted[0],))
    if blocked:
        raise HTTPException(429, "too_many_attempts")
    return int(inserted[0])


@router.post("/login")
def login(body: LoginRequest, request: Request, response: Response) -> SessionInfo:
    """Check the credentials and open a session."""
    database: Database = request.app.state.database
    settings: Settings = request.app.state.settings
    email = body.email.strip().lower()
    client_ip = request.client.host if request.client else "unknown"
    _register_attempt(database, email, client_ip)

    with database.transaction() as conn:
        account = conn.execute(
            "select user_id, org_id, role, password_hash from app.user_account where email = %s",
            (email,),
        ).fetchone()
    # Hashing happens outside any transaction: it is slow on purpose.
    if not verify_password(account[3] if account else None, body.password) or account is None:
        raise HTTPException(401, "invalid_credentials")

    user_id, org_id, role, _ = account
    token, csrf_token = new_token(), new_token()
    with database.transaction() as conn:
        conn.execute(
            "delete from app.login_failure where email = %s and client_ip = %s", (email, client_ip)
        )
        conn.execute("delete from app.session where expires_at <= now()")
        previous = request.cookies.get(_cookie_name(settings))
        if previous:
            # This browser is about to forget it, so it must not stay valid.
            conn.execute("delete from app.session where token_hash = %s", (token_digest(previous),))
        conn.execute(
            "insert into app.session (token_hash, user_id, csrf_token, expires_at)"
            " values (%s, %s, %s, now() + make_interval(hours => %s))",
            (token_digest(token), user_id, csrf_token, settings.session_hours),
        )
    response.set_cookie(
        _cookie_name(settings),
        token,
        max_age=settings.session_hours * 3600,
        path="/",
        secure=settings.cookie_secure,
        httponly=True,
        samesite="lax",
    )
    return _session_info(database, CurrentUser(user_id, org_id, email, role, csrf_token))


@router.get("/me")
def me(request: Request, user: Annotated[CurrentUser, Depends(session_user)]) -> SessionInfo:
    """Who am I: always answered, since this is how a page learns that its session changed."""
    return _session_info(request.app.state.database, user)


@router.post("/logout", status_code=204, dependencies=[Depends(require_csrf)])
def logout(request: Request, response: Response) -> None:
    """Delete the session on the server, then the cookie."""
    database: Database = request.app.state.database
    settings: Settings = request.app.state.settings
    with database.transaction() as conn:
        conn.execute(
            "delete from app.session where token_hash = %s",
            (token_digest(request.cookies[_cookie_name(settings)]),),
        )
    response.delete_cookie(
        _cookie_name(settings),
        path="/",
        secure=settings.cookie_secure,
        httponly=True,
        samesite="lax",
    )
