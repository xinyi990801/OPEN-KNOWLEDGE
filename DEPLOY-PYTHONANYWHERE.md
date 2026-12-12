# PythonAnywhere 固定地址部署（生产版）

> 这份是 OpenGrow 当前固定地址的站点配置。通用、可交给其他 AI 复现的步骤见：
> `submission/固定链接部署教程-PythonAnywhere.md`

固定地址：

```text
https://xinyi990801.pythonanywhere.com/
```

## 生产环境文件

WSGI 和更新脚本必须读同一份 `/home/xinyi990801/opengrow/.env.production`。从仓库模板创建后填入真实密钥：

```bash
cp /home/xinyi990801/opengrow/.env.production.example /home/xinyi990801/opengrow/.env.production
chmod 600 /home/xinyi990801/opengrow/.env.production
```

模板在 `.env.production.example`。不要把真实文件提交到 Git。

## 生产 WSGI 必须包含

```python
import os
import sys
from pathlib import Path

path = "/home/xinyi990801/opengrow"
if path not in sys.path:
    sys.path.insert(0, path)

env_file = Path(path) / ".env.production"
if not env_file.is_file():
    raise RuntimeError("Missing .env.production")
for line in env_file.read_text(encoding="utf-8").splitlines():
    line = line.strip()
    if line and not line.startswith("#") and "=" in line:
        key, value = line.split("=", 1)
        os.environ[key.strip()] = value.strip().strip('"').strip("'")

os.environ["DJANGO_SETTINGS_MODULE"] = "opengrow.settings"

from django.core.wsgi import get_wsgi_application
application = get_wsgi_application()
```

## Web 页面配置

- Source code：`/home/xinyi990801/opengrow`
- Working directory：`/home/xinyi990801/opengrow`
- Static files：`/static/` → `/home/xinyi990801/opengrow/staticfiles`
- Virtualenv：留空（依赖用 `pip3.12 install --user`）

## 更新顺序

```bash
# 更新脚本会自动读取 .env.production，并在迁移前校验 SQLite 目标库
bash "$HOME/opengrow/scripts/pa_update.sh"
```

手工等价命令：

```bash
set -a; . "$HOME/opengrow/.env.production"; set +a
cd "$HOME/opengrow"
python3.12 manage.py check_db_target --require-sqlite "$HOME/opengrow/opengrow.sqlite3"
git pull --ff-only
python3.12 manage.py migrate --noinput
python3.12 manage.py seed_balcony
python3.12 manage.py seed_gardening_guides
python3.12 manage.py sync_knowledge --output data/knowledge-content.json --page-output data/knowledge-page-copy.json
python3.12 manage.py collectstatic --noinput
```

然后 Web 页面 Reload。

## 运营账号

不要在更新脚本里自动创建或重置运营账号，也不要把固定密码写进仓库。  
第一次创建时使用：

```bash
python3.12 manage.py prepare_public_beta --password '一次性强密码'
```

之后不要重复运行，避免把轮换后的密码改回去。

## 免费版限制

- 一个 Web App
- 不能创建定时任务
- Web App 有到期日，需要续期
- SQLite 适合小流量；备份需手动或升级账号

## 监控与备份

### 健康检查

```text
https://xinyi990801.pythonanywhere.com/health/
```

正常返回：

```json
{"ok": true, "database": true, "pending_migrations": 0}
```

如果数据库不可用或有未执行迁移，返回 503。可把它接到 UptimeRobot 等外部监控，每 5 分钟探测一次。

### 备份

```bash
bash "$HOME/opengrow/scripts/backup_pythonanywhere.sh"
```

命令会：

- 校验当前 SQLite 路径
- 生成一致性备份到 `opengrow/backups/`
- 用 `PRAGMA integrity_check` 校验备份
- 默认保留 14 天

`scripts/pa_update.sh` 每次更新前也会自动备份。免费版不能设置定时任务，建议至少每天手动执行一次，并定期把备份下载到本地。

### 恢复演练

```bash
cd "$HOME/opengrow"
python3.12 manage.py check_db_target --require-sqlite "$HOME/opengrow/opengrow.sqlite3"
# 停止 Web App 后，用备份文件替换 opengrow.sqlite3
cp backups/opengrow-YYYYMMDD-HHMMSS.sqlite3 opengrow.sqlite3
python3.12 manage.py check
```

没有实际恢复演练的备份不算备份。
