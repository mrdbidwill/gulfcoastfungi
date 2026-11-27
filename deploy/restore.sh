#!/bin/bash
# Restore a pg_dump custom-format file into the site's database (first launch on the new stack, or a recovery).
# Runs on the machine that has the Compose stack. Usage: deploy/restore.sh DUMP.dump [compose file]
# The PostGIS image creates its own extensions (postgis, postgis_topology, postgis_tiger_geocoder, fuzzystrmatch)
# with their tables when the database is first made; those entries are skipped so the restore never collides with
# them. Everything else (the site's tables and data) is restored, stopping at the first error.
set -euo pipefail
DUMP="$1"
COMPOSE="docker compose -f ${2:-docker-compose.prod.yml}"
$COMPOSE up -d --wait db
$COMPOSE cp "$DUMP" db:/tmp/restore.dump
$COMPOSE exec -T db sh -c '
  pg_restore -l /tmp/restore.dump \
    | grep -Ev " (EXTENSION|SCHEMA) - (fuzzystrmatch|postgis|postgis_tiger_geocoder|postgis_topology|tiger|tiger_data|topology) " \
    | grep -Ev " COMMENT - (EXTENSION|SCHEMA) (fuzzystrmatch|postgis|postgis_tiger_geocoder|postgis_topology|tiger|tiger_data|topology)( |$)" \
    | grep -Ev " (tiger|tiger_data|topology) " \
    | grep -Ev " TABLE DATA public spatial_ref_sys " > /tmp/restore.list
  pg_restore --no-owner --no-privileges --exit-on-error -U gulfcoastfungi -d gulfcoastfungi -L /tmp/restore.list /tmp/restore.dump
  rm /tmp/restore.dump /tmp/restore.list'
echo "restored $DUMP"
