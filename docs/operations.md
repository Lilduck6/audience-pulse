# Local demonstration operations

From the checkout, copy `.env.example` to `.env` on first use. Select the same
Compose project on every run so that the database volume stays attached.
Use a recent Docker Compose v2 with support for the `!reset` YAML tag.

```sh
docker compose -f docker-compose.yml -f infra/docker-compose.demo.yml up -d --build web
curl --fail http://127.0.0.1:8080/api/v1/health
docker compose -f docker-compose.yml -f infra/docker-compose.demo.yml run --rm --build e2e
```

The browser connects over HTTP on loopback. PostgreSQL and the API have no
published ports. The fictional accounts use the local credentials in the
environment file. The Compose project used for the recorded rehearsal was
`pulse-e2e`; add `-p pulse-e2e` to operate that particular stack.

## Back up before an update

In the following POSIX shell commands, set the Compose project to the running
instance and choose a private backup directory outside the checkout. The
archive includes account hashes and session data.

```sh
set -eu
umask 077
: "${COMPOSE_PROJECT_NAME:?Set the running Compose project name}"
: "${BACKUP_DIR:?Set a private backup directory outside the repository}"
mkdir -p "$BACKUP_DIR"
db=$(docker compose ps -q db)
archive=$(mktemp "$BACKUP_DIR/pulse-XXXXXXXX.dump")
docker exec "$db" pg_dump -U pulse_owner -Fc pulse > "$archive"
docker exec -i "$db" pg_restore --list < "$archive" > /dev/null
```

Record the current Git commit alongside the backup. After updating the checkout,
run the startup, health and browser checks above. To revert an application-only
change with a compatible schema, rebuild the previous commit against the same
volume. For a schema change, rehearse recovery into a separate database first.

## Rehearse a restore

In the same shell, create a fresh database in the existing cluster. The
application database remains online and the existing roles own the restored
objects. For recovery on a fresh cluster, provision the roles first.

```sh
restore_db=pulse_rehearsal_$(date +%Y%m%d%H%M%S)
docker exec "$db" createdb -U pulse_owner "$restore_db"
docker exec -i "$db" pg_restore --exit-on-error -U pulse_owner -d "$restore_db" < "$archive"
counts='select (select count(*) from gold.organisation), (select count(*) from gold.broadcast), (select count(*) from gold.audience), (select count(*) from app.user_account)'
docker exec "$db" psql -U pulse_owner -d pulse -Atc "$counts"
docker exec "$db" psql -U pulse_owner -d "$restore_db" -Atc "$counts"
```

The filmed dataset and its rehearsal restore each contained 2 organisations,
152,092 broadcasts, 1,520,920 audience rows and 4 accounts. Stop the local stack
with `docker compose -f docker-compose.yml -f infra/docker-compose.demo.yml down`.
The named volume retains its data.
