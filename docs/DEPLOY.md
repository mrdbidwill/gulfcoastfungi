# Deploying gulfcoastfungi.com

Server, DNS, certificates, backups off the server, and GitHub: the Website Administrator project (WORKSPACE.md §5a).
This file covers deploying the app. Taken from the old site's DEPLOY_NOTES.md (2026-11-01 to 2026-11-23), without the
retired Records section, and updated for this repository.

| Piece | Where |
|---|---|
| Server | Hostinger KVM 2 `srv628878`, 85.31.233.192, Ubuntu 24.04; shared with fungalcharacters.org and others |
| Deploy user | `gcf`, key-only SSH, in the docker group |
| SSH key (Mac) | `~/.ssh/gulfcoastfungi_deploy` (ed25519, comment `gulfcoastfungi-deploy`); installed on the server by the Website Administrator |
| Code | `/home/gcf/gulfcoastfungi/` (copied from the Mac by `deploy/deploy.sh`) |
| Secrets | `/home/gcf/gulfcoastfungi/.env` (only on the server; template `.env.example`) |
| App | Docker Compose project `gulfcoastfungi` (`docker-compose.prod.yml`), gunicorn on `127.0.0.1:8010` |
| Database | PostgreSQL 17 + PostGIS 3.5 (`postgis/postgis:17-3.5`), volume `gulfcoastfungi_pgdata` |
| Web server | nginx, block `deploy/nginx_gulfcoastfungi.conf` (installed by the Website Administrator): everything proxied to the app; .org, www and gulfcoastalfungi.* redirect; /track/ limited to 30 lookups a minute per address |
| Certificate | Let's Encrypt, cert-name `gulfcoastfungi.com`, eight names, auto-renew |
| Backups | nightly `deploy/backup.sh` (gcf's crontab, 03:47 UTC) → `/home/gcf/backups/daily_<date>.dump` (14 kept) and `monthly_<yyyy-mm>.dump` (6 kept); pulled to the Mac daily by the Website Administrator |

## Who does what
- **Website Administrator:** the server (user, folders, docker group, crontab), nginx, DNS, certificates, the key.
- **This project (Claude in VS Code):** deploys the app with `deploy/deploy.sh`, after the checks pass.

## Commands (Claude runs them from the repository folder on the Mac)
- Update the site: `deploy/deploy.sh` — copies the code (never `.env`), rebuilds, restarts; migrations run at start.
  It refuses to run if `hosted/` or `data/held/` is missing (kept on the Mac only; DATA_LICENSE.md).
- First launch on a new database: `deploy/deploy.sh --restore <dump>` — loads a `pg_dump -Fc` file through
  `deploy/restore.sh`, which skips the objects the PostGIS image creates itself.
- Logs: `ssh -i ~/.ssh/gulfcoastfungi_deploy gcf@85.31.233.192 'cd gulfcoastfungi && docker compose -f docker-compose.prod.yml logs --tail 100 web'`
- Shell: the same with `run --rm web python manage.py shell`.

## Data refresh (the Data pages)
From the repository folder (every request through `tools/throttle.py`, 1 a second, stop on HTTP 429):
- States and provinces: `python3 -m tools.inat_dna_counts` (about 6 minutes).
- Counties: `python3 -m tools.inat_county_counts national_county2020.txt` (about 30 minutes; the Census county list
  is downloaded by hand from census.gov).
- Field list for iNaturalist Help: `python3 -m tools.inat_field_list` (about 30 minutes), then
  `python3 -m tools.inat_help_check https://gulfcoastfungi.com/data/inat-help/` to re-test the examples.
Then run the tests, commit the new CSV/JSON files, and deploy. The pages always use the newest dated file.
