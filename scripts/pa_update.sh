#!/usr/bin/env bash
set -euo pipefail
cd "$HOME/opengrow"
git pull --ff-only
python3.12 manage.py prepare_public_beta
python3.12 manage.py seed_gardening_guides
python3.12 manage.py sync_knowledge --output data/knowledge-content.json --page-output data/knowledge-page-copy.json
python3.12 manage.py collectstatic --noinput
echo OPENGROW_FINAL_DONE
