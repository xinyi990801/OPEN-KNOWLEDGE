#!/usr/bin/env bash
set -euo pipefail
pip install -r requirements.txt
python manage.py collectstatic --noinput
python manage.py migrate --noinput
python manage.py seed_opengrow
python manage.py seed_learning
python manage.py ensure_demo_account
python manage.py seed_supplement_methods
python manage.py seed_verified_supplement_batch
python manage.py seed_verified_supplement_batch --file data/supplement-verified-batch2.json

python manage.py seed_verified_supplement_batch --file data/supplement-verified-batch3.json

python manage.py seed_verified_supplement_batch --file data/supplement-verified-batch4.json

python manage.py seed_verified_supplement_batch --file data/supplement-verified-batch5.json

python manage.py seed_verified_supplement_batch --file data/supplement-verified-batch6.json

python manage.py seed_verified_supplement_batch --file data/supplement-verified-batch7.json

python manage.py seed_verified_supplement_batch --file data/supplement-verified-batch8.json

python manage.py seed_verified_supplement_batch --file data/supplement-verified-batch9.json

python manage.py seed_ncsu_supplement_batch

python manage.py seed_pfaf_supplement_batch

python manage.py seed_pfaf_supplement_batch --file data/pfaf-supplements-remaining.json

python manage.py seed_verified_supplement_batch --file data/supplement-verified-batch10.json
