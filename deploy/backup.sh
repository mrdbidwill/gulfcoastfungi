#!/bin/bash
# Nightly database backup on the VPS; replaces /home/gcf/backup_db.sh (gcf's crontab: 47 3 * * *).
# Keeps 14 daily and 6 monthly dumps in /home/gcf/backups/, named as the Mac's backup pull expects
# (Website_Admin/tools/pull_server_backups.py: daily_*.dump, monthly_*.dump, pg_dump custom format).
set -euo pipefail
umask 077   # dumps hold password hashes and email addresses: readable by gcf only
APP=/home/gcf/gulfcoastfungi
DIR=/home/gcf/backups
mkdir -p "$DIR"
cd "$APP"
TODAY=$(date +%F)
docker compose -f docker-compose.prod.yml exec -T db pg_dump -Fc -U gulfcoastfungi gulfcoastfungi > "$DIR/daily_$TODAY.dump.part"
mv "$DIR/daily_$TODAY.dump.part" "$DIR/daily_$TODAY.dump"
if [ "$(date +%d)" = "01" ]; then cp "$DIR/daily_$TODAY.dump" "$DIR/monthly_$(date +%Y-%m).dump"; fi
ls -1t "$DIR"/daily_*.dump | tail -n +15 | xargs -r rm --
ls -1t "$DIR"/monthly_*.dump 2>/dev/null | tail -n +7 | xargs -r rm --
# Remove expired sign-in sessions.
docker compose -f docker-compose.prod.yml exec -T web python manage.py clearsessions
