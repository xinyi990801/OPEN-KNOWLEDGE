# PythonAnywhere 固定地址部署（生产版）

> 这份是 OpenGrow 当前固定地址的站点配置。通用、可交给其他 AI 复现的步骤见：
> `submission/固定链接部署教程-PythonAnywhere.md`

固定地址：

```text
https://xinyi990801.pythonanywhere.com/
```

## 生产 WSGI 必须包含

```python
import os
import sys

path = "/home/xinyi990801/opengrow"
if path not in sys.path:
    sys.path.insert(0, path)

os.environ["DJANGO_SETTINGS_MODULE"] = "opengrow.settings"
os.environ["OPENGROW_DEBUG"] = "0"
os.environ["OPENGROW_SECRET_KEY"] = "从密码管理器读取，不写进仓库"
os.environ["OPENGROW_ALLOW_SQLITE"] = "1"
os.environ["OPENGROW_HOSTS"] = "xinyi990801.pythonanywhere.com"
os.environ["OPENGROW_TRUSTED_ORIGINS"] = "https://xinyi990801.pythonanywhere.com"
os.environ["OPENGROW_TRUST_PROXY"] = "1"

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
cd "$HOME/opengrow"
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
