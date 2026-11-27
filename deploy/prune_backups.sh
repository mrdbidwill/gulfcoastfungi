#!/bin/bash
# Keep the newest 14 daily and 6 monthly dumps in a backup folder; delete older ones. Used by deploy/backup.sh.
# Safe when a kind has no files yet (no monthly dump exists before the 1st of a month): nothing to delete is not an
# error. The names carry the date (daily_2026-11-27.dump, monthly_2026-12.dump), so name order is age order.
# Usage: deploy/prune_backups.sh DIR     (tests: tools/test_backup.py)
set -euo pipefail
DIR="$1"

prune() {
  local pattern="$1" keep="$2" i
  shopt -s nullglob
  local files=("$DIR"/$pattern)
  shopt -u nullglob
  for ((i = 0; i < ${#files[@]} - keep; i++)); do
    rm -- "${files[i]}"
  done
}

prune 'daily_*.dump' 14
prune 'monthly_*.dump' 6
