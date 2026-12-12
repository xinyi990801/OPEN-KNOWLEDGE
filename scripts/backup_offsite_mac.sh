#!/usr/bin/env bash
# Off-site copy of the production SQLite database to this Mac.
# Token is read from ~/.opengrow-backup.env, never committed.
set -euo pipefail
ENV_FILE="${OPENGROW_OFFSITE_ENV:-$HOME/.opengrow-backup.env}"
DEST="${OPENGROW_BACKUP_DIR:-$HOME/OpenGrowBackups}"
KEEP_DAYS="${OPENGROW_BACKUP_KEEP_DAYS:-14}"
if [ ! -f "$ENV_FILE" ]; then
  echo "Missing $ENV_FILE" >&2
  exit 1
fi
set -a
. "$ENV_FILE"
set +a
mkdir -p "$DEST"
stamp="$(date +%Y%m%d-%H%M%S)"
target="$DEST/opengrow-$stamp.sqlite3"
url="https://www.pythonanywhere.com/api/v0/user/${PYTHONANYWHERE_USER}/files/path/home/${PYTHONANYWHERE_USER}/opengrow/opengrow.sqlite3"
echo "[$(date)] downloading production database"
trap 'rm -f "$target"' ERR
curl -fsSL --retry 5 --retry-delay 10 --max-time 900 -H "Authorization: Token ${PYTHONANYWHERE_TOKEN}" "$url" -o "$target"
if [ "$(sqlite3 "$target" 'PRAGMA integrity_check;' 2>/dev/null)" != "ok" ]; then
  echo "integrity check failed; removing $target" >&2
  rm -f "$target"
  exit 1
fi
rm -f "$target-shm" "$target-wal"
echo "[$(date)] backup ok: $target ($(du -h "$target" | cut -f1))"
find "$DEST" -name 'opengrow-*.sqlite3' -type f -mtime +"$KEEP_DAYS" -delete
