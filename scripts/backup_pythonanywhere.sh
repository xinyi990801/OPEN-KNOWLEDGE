#!/usr/bin/env bash
set -euo pipefail
ENV_FILE="$HOME/opengrow/.env.production"
if [ ! -f "$ENV_FILE" ]; then echo "Missing $ENV_FILE" >&2; exit 1; fi
set -a; . "$ENV_FILE"; set +a
cd "$HOME/opengrow"
python3.12 manage.py check_db_target --require-sqlite "$HOME/opengrow/opengrow.sqlite3"
python3.12 manage.py backup_db --keep-days 14
echo OPENGROW_BACKUP_DONE
