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
The counts refresh by themselves once a month (DECISIONS.md 2026-12-17). launchd on the Mac starts
`tools/monthly_refresh.py` every morning at 5:10, or at the next wake (`com.wrj.gulfcoastfungi-refresh`; log
`~/Library/Logs/gulfcoastfungi_refresh.log`). From the 1st it collects the month's counts and the
iNaturalist Help field list and the home page's figures for Tammy (about 2,000 requests, one every 3 seconds, at most 1,000 a run, so two or three
mornings), checks them, runs the page tests, commits and pushes the new files in `data/`, deploys them alone (`deploy/deploy.sh --data`), and checks the live pages. On other days it does nothing. A
macOS notification says when new counts are up, or what stopped it; it tries again the next morning. It needs Docker
running and the repository on `main` with nothing else waiting to be pushed.

- Install, or reinstall after the folder moves: `/opt/homebrew/opt/python@3.13/bin/python3.13 -m tools.install_monthly_refresh`.
- Run it now: `python3 -m tools.monthly_refresh`. One kind of count only: `python3 -m tools.inat_dna_counts` (about 14
  minutes) or `python3 -m tools.inat_county_counts` (about 55 minutes, two runs).
- Counts that failed the checks wait in `data/held/new/`. If they are right after all, move the
  `inat_dna_counts`, `inat_county_counts` or `inat_fields` file to `data/` (and `inat_field_descriptions` to
  `data/held/`, never `data/`: it stays out of git) and run it. A field list or Tammy's figures that fail are held
  back alone: the counts still go up, and the next month collects them again.
- Compare any two dates: `python3 -m tools.compare_counts counties 2026-11-03 2026-12-17`. Every dated file stays in
  `data/`; the pages use the newest, and the Baseline page compares it with the first.

The example searches on iNaturalist Help are re-tested by hand: `python3 -m tools.inat_help_check https://gulfcoastfungi.com/data/inat-help/`,
then set `HELP_TESTED` in `pages/inat_help.py`.
