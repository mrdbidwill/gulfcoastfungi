#!/bin/bash
# Deploy the code from this Mac to the VPS and restart the site. Claude runs this (docs/DEPLOY.md).
# Usage: deploy/deploy.sh                      (code update)
#        deploy/deploy.sh --restore DUMP.dump  (first launch: load a pg_dump custom-format copy of the database)
set -euo pipefail
cd "$(dirname "$0")/.."
HOST=gcf@85.31.233.192
APP=/home/gcf/gulfcoastfungi
SSH="ssh -i $HOME/.ssh/gulfcoastfungi_deploy -o IdentitiesOnly=yes -o BatchMode=yes"
COMPOSE="docker compose -f docker-compose.prod.yml"
# Files kept off GitHub but served by the site (DATA_LICENSE.md). Stop rather than deploy a site missing them.
for f in hosted/lumen_granuli_praecisi_v1_0/index.html data/held; do
  [ -e "$f" ] || { echo "missing $f (kept on the Mac, not in git): not deploying" >&2; exit 1; }
done
# macOS's rsync (openrsync) has no --chmod; standard permissions are set on the server after copying.
rsync -az --delete -e "$SSH" \
  --exclude .git --exclude .env --exclude .venv --exclude node_modules --exclude __pycache__ --exclude staticfiles \
  ./ "$HOST:$APP/"
$SSH $HOST "cd $APP && find . -path ./.env -prune -o -type d -exec chmod 755 {} + -o -type f -exec chmod 644 {} + && chmod +x deploy/*.sh && chmod 600 .env"

if [ "${1:-}" = "--restore" ]; then
  DUMP="$2"
  scp -i "$HOME/.ssh/gulfcoastfungi_deploy" -o IdentitiesOnly=yes -o BatchMode=yes "$DUMP" "$HOST:/tmp/gulfcoastfungi_restore.dump"
  $SSH $HOST "cd $APP && deploy/restore.sh /tmp/gulfcoastfungi_restore.dump && rm /tmp/gulfcoastfungi_restore.dump"
fi
$SSH $HOST "cd $APP && $COMPOSE up -d --build && $COMPOSE ps"
