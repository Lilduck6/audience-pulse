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
The named volumes retain their data.

## Back up and rehearse the alerts (MongoDB)

Alerts and the history of rule changes live in MongoDB, one database per
organisation. The rules themselves are in PostgreSQL, so the backup above covers
them. Back both up at the same time: nothing keeps the two copies in step.

In the same shell, this dumps each database and restores it under another name,
which no application account can read.

```sh
mongo=$(docker compose ps -q mongo)
for org in boreal sextant; do
  archive=$(mktemp "$BACKUP_DIR/pulse-$org-XXXXXXXX.archive")
  docker exec "$mongo" bash -c 'mongodump --quiet -u "$MONGO_INITDB_ROOT_USERNAME" \
    --authenticationDatabase admin \
    --config <(printf "password: \"%s\"\n" "$MONGO_INITDB_ROOT_PASSWORD") \
    --db "pulse_$1" --archive' bash "$org" > "$archive"
  docker exec -i "$mongo" bash -c 'mongorestore --quiet -u "$MONGO_INITDB_ROOT_USERNAME" \
    --authenticationDatabase admin \
    --config <(printf "password: \"%s\"\n" "$MONGO_INITDB_ROOT_PASSWORD") \
    --archive --nsFrom "pulse_$1.*" --nsTo "rehearsal_$1.*"' bash "$org" < "$archive"
done
counts='for (const org of ["boreal", "sextant"]) for (const prefix of ["pulse_", "rehearsal_"]) {
  const d = db.getSiblingDB(prefix + org);
  print(prefix + org, d.alerts.countDocuments(), d.rule_journal.countDocuments(),
        d.alerts.getIndexes().length, d.rule_journal.getIndexes().length);
}'
login='db.getSiblingDB("admin").auth(process.env.MONGO_INITDB_ROOT_USERNAME, process.env.MONGO_INITDB_ROOT_PASSWORD);'
docker exec "$mongo" mongosh --quiet --eval "$login $counts"
```

Each line gives the alerts, history lines and indexes of one database: the
restored copy must show the same numbers as its source. Then remove the two copies,
which would otherwise stay on the server and collide with the next rehearsal:

```sh
drop='for (const org of ["boreal", "sextant"]) db.getSiblingDB("rehearsal_" + org).dropDatabase();'
docker exec "$mongo" mongosh --quiet --eval "$login $drop"
```

Rehearsed on a throwaway stack holding one rule change and one alert: 1 and 1
document for Boréal, none for Sextant, two indexes on each collection, the same
before and after. Recovery into an empty server has not been rehearsed; run
`alerts-init` first so that the accounts exist.

## Update an installation from 0.1.0

Back up PostgreSQL as above (0.1.0 has no MongoDB) and note the four PostgreSQL
numbers. Then, without changing `.env`:

```sh
docker compose -f docker-compose.yml -f infra/docker-compose.demo.yml up -d --build web
docker compose -f docker-compose.yml -f infra/docker-compose.demo.yml run --rm --build alerts-init
docker compose -f docker-compose.yml -f infra/docker-compose.demo.yml run --rm --build e2e
```

The first command adds the new tables and keeps the data. The second prepares the
alert databases; without it, everything but alerts works. With no MongoDB password
in `.env`, the local example values apply, which `alerts-init` accepts only when
`PULSE_LOCAL_DEMO=true`. The last one plays the journeys that only read. The four
PostgreSQL numbers must not change. Do not run `advance` or set `PULSE_E2E_WRITE`
on data you want to keep as it is.
