"""Accounts, sessions and failed sign-in attempts."""

from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

# These tables are read before the organisation is known, so they carry no row-level security.
# See docs/adr/0002.
_UPGRADE = """
create schema app;

create table app.user_account (
    user_id bigint generated always as identity primary key,
    org_id text not null references gold.organisation,
    email text not null unique check (email = lower(btrim(email))),
    password_hash text not null,
    role text not null check (role in ('admin', 'analyst'))
);
create table app.session (
    token_hash text primary key,
    user_id bigint not null references app.user_account on delete cascade,
    csrf_token text not null,
    expires_at timestamptz not null
);
create index on app.session (expires_at);
create table app.login_failure (
    attempt_id bigint generated always as identity primary key,
    email text not null,
    client_ip text not null,
    failed_at timestamptz not null default now()
);
create index on app.login_failure (email, client_ip, failed_at);

grant usage on schema app to pulse_app;
grant select on app.user_account to pulse_app;
grant select, insert, delete on app.session to pulse_app;
grant select, insert, delete on app.login_failure to pulse_app;
"""


def upgrade() -> None:
    """Create the authentication tables with the least the application needs."""
    op.execute(_UPGRADE)


def downgrade() -> None:
    """Drop the authentication tables."""
    op.execute("drop schema app cascade")
