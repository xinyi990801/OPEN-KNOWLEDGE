#!/usr/bin/env bash
set -euo pipefail
ENV_FILE="$HOME/opengrow/.env.production"
if [ ! -f "$ENV_FILE" ]; then
  echo "Missing production environment file: $ENV_FILE" >&2
  echo "Refusing to migrate against an unknown database." >&2
  exit 1
fi
set -a
. "$ENV_FILE"
set +a
cd "$HOME/opengrow"
git pull --ff-only
python3.12 manage.py check_db_target --require-sqlite "$HOME/opengrow/opengrow.sqlite3"
python3.12 manage.py backup_db --keep-days 14
python3.12 manage.py migrate --noinput
python3.12 manage.py seed_balcony
python3.12 manage.py seed_gardening_guides
python3.12 manage.py sync_knowledge --output data/knowledge-content.json --page-output data/knowledge-page-copy.json
python3.12 manage.py collectstatic --noinput
echo OPENGROW_UPDATE_DONE
