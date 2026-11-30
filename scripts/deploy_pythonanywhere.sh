#!/usr/bin/env bash
set -euo pipefail
cd "$HOME/opengrow"
echo "== 安装依赖 =="
pip3 install --user -r requirements.txt
echo "== 初始化数据库 =="
python3 manage.py migrate --noinput
python3 manage.py seed_opengrow
python3 manage.py seed_learning
python3 manage.py ensure_demo_account
python3 manage.py seed_supplement_methods
for f in data/supplement-verified-batch*.json; do
  [ -f "$f" ] && python3 manage.py seed_verified_supplement_batch --file "$f"
done
python3 manage.py seed_ncsu_supplement_batch
python3 manage.py seed_pfaf_supplement_batch
python3 manage.py seed_pfaf_supplement_batch --file data/pfaf-supplements-remaining.json || true
echo "== 收集静态文件 =="
python3 manage.py collectstatic --noinput
echo "== 完成 =="
