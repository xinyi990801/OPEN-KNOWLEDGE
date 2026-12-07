#!/usr/bin/env bash
set -euo pipefail
pip install -r requirements.txt
python manage.py collectstatic --noinput
python manage.py migrate --noinput
python manage.py seed_opengrow
python manage.py seed_balcony
python manage.py seed_balcony_sources
python manage.py seed_crop_nutrients
python manage.py seed_gardening_guides
python manage.py sync_knowledge --output data/knowledge-content.json --page-output data/knowledge-page-copy.json
python manage.py seed_learning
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
