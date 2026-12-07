"""Gold schema and the restricted application role."""

import os

from alembic import op
from psycopg import sql

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

_TABLES = """
create schema gold;

create table gold.organisation (
    org_id text primary key check (org_id <> ''),
    name text not null
);
create table gold.channel (
    channel_id text primary key,
    name text not null,
    sort_order integer not null,
    org_id text references gold.organisation
);
create table gold.programme (
    programme_id integer primary key,
    channel_id text not null references gold.channel,
    title text not null,
    genre text not null
);
create table gold.broadcast (
    broadcast_id bigint primary key,
    channel_id text not null references gold.channel,
    programme_id integer not null references gold.programme,
    air_date date not null,
    start_time time not null,
    duration_min integer not null check (duration_min > 0)
);
create index on gold.broadcast (air_date, channel_id);
create table gold.audience (
    broadcast_id bigint not null references gold.broadcast on delete cascade,
    platform text not null check (platform in ('live', 'replay7')),
    age_group text not null check (age_group in ('4-14', '15-34', '35-49', '50-64', '65+')),
    minutes_viewed bigint not null check (minutes_viewed >= 0),
    primary key (broadcast_id, platform, age_group)
);
create table gold.daily_channel (
    air_date date not null,
    channel_id text not null references gold.channel,
    org_id text references gold.organisation,
    live_minutes bigint not null,
    replay_minutes bigint not null,
    primary key (air_date, channel_id)
);
create index on gold.daily_channel (org_id, air_date);
create table gold.daily_market (
    air_date date primary key,
    live_minutes bigint not null
);
create table gold.load_batch (
    batch_id bigint generated always as identity primary key,
    loaded_at timestamptz not null default now(),
    first_date date not null,
    last_date date not null
);
"""

_ACCESS = """
grant usage on schema gold to pulse_app;
grant select on gold.organisation, gold.channel, gold.daily_channel,
    gold.daily_market, gold.load_batch to pulse_app;

-- Second barrier, after the filter in the API's queries. Without app.org_id nothing matches.
alter table gold.organisation enable row level security;
alter table gold.channel enable row level security;
alter table gold.daily_channel enable row level security;
create policy own_organisation on gold.organisation for select to pulse_app
    using (org_id = current_setting('app.org_id', true));
create policy own_channels on gold.channel for select to pulse_app
    using (org_id = current_setting('app.org_id', true));
create policy own_days on gold.daily_channel for select to pulse_app
    using (org_id = current_setting('app.org_id', true));
"""


def _create_application_role(password: str) -> None:
    """Create or update the login role the API uses. Roles are shared by all databases."""
    op.execute(
        """
        do $$
        begin
            if not exists (select 1 from pg_roles where rolname = 'pulse_app') then
                create role pulse_app;
            end if;
        end $$
        """
    )
    # Run on the driver's cursor, so nothing is parsed as SQLAlchemy parameters.
    cursor = op.get_bind().connection.cursor()
    # Hash on this side: statements can be written to server logs.
    verifier = cursor.connection.pgconn.encrypt_password(
        password.encode(), b"pulse_app", b"scram-sha-256"
    )
    statement = sql.SQL(
        "alter role pulse_app with login nosuperuser nocreatedb nocreaterole"
        " noreplication nobypassrls password {}"
    ).format(sql.Literal(verifier.decode()))
    cursor.execute(statement.as_string())
    cursor.close()


def upgrade() -> None:
    """Create the schema and give the application role read access to what it needs."""
    password = os.environ.get("PULSE_APP_PASSWORD")
    if not password:
        raise RuntimeError("PULSE_APP_PASSWORD is not set (see .env.example)")
    op.execute(_TABLES)
    _create_application_role(password)
    op.execute(_ACCESS)


def downgrade() -> None:
    """Drop the schema. The role stays: other databases may use it."""
    op.execute("drop schema gold cascade")
