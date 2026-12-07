"""Alert rules, simulated incidents and the mark of days left to evaluate."""

from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None

_UPGRADE = """
-- Target of the foreign key below: a channel together with its owner.
alter table gold.channel add constraint channel_id_org_id unique (channel_id, org_id);

create table app.alert_rule (
    -- Random, so that an identifier says nothing about other organisations' activity.
    rule_id uuid primary key default gen_random_uuid(),
    org_id text not null references gold.organisation,
    channel_id text not null,
    drop_percent integer not null check (drop_percent between 1 and 90),
    active boolean not null default true,
    created_at timestamptz not null default now(),
    unique (org_id, channel_id, drop_percent),
    -- A rule can only watch a channel of its own organisation.
    foreign key (channel_id, org_id) references gold.channel (channel_id, org_id)
);
alter table app.alert_rule enable row level security;
create policy own_rules on app.alert_rule to pulse_app
    using (org_id = current_setting('app.org_id', true))
    with check (org_id = current_setting('app.org_id', true));
grant select, delete on app.alert_rule to pulse_app;
-- The identifier, the date and the initial state always come from the defaults above.
grant insert (org_id, channel_id, drop_percent) on app.alert_rule to pulse_app;
grant update (active) on app.alert_rule to pulse_app;

-- Written by the loader only: the application has no privilege on it.
create table gold.simulated_incident (
    air_date date not null,
    channel_id text not null references gold.channel,
    drop_percent integer not null check (drop_percent between 1 and 99),
    primary key (air_date, channel_id)
);

-- Every organisation reads load_batch: a bare flag, never which channel or how much.
alter table gold.load_batch add column needs_evaluation boolean not null default false;
"""

_DOWNGRADE = """
alter table gold.load_batch drop column needs_evaluation;
drop table gold.simulated_incident;
drop table app.alert_rule;
alter table gold.channel drop constraint channel_id_org_id;
"""


def upgrade() -> None:
    """Add what alerts need in PostgreSQL, without touching existing rows."""
    op.execute(_UPGRADE)


def downgrade() -> None:
    """Remove it. Alert rules are lost."""
    op.execute(_DOWNGRADE)
