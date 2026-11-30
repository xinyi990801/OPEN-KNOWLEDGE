# 部署到 PythonAnywhere（固定地址）

用户名：`xinyi990801`  
固定地址：`https://xinyi990801.pythonanywhere.com`

## 1. 创建 Web App

PythonAnywhere 后台 → **Web** → **Add a new web app**：

- 选 **Manual configuration**
- Python 版本选 **3.10**（或平台提供的 3.10+）
- 创建后先不要改其他东西

## 2. 在 Bash console 拉代码并初始化

打开 PythonAnywhere 的 **Consoles → Bash**，执行：

```bash
git clone --depth 1 https://github.com/xinyi990801/OPEN-KNOWLEDGE.git "$HOME/opengrow"
cd "$HOME/opengrow"
bash scripts/deploy_pythonanywhere.sh
```

这一步会安装依赖、建库、导入演示账号和补充法、收集静态文件。第一次可能需要几分钟。

## 3. 配置 Web App

回到 **Web** 页面：

### Source code

```text
/home/xinyi990801/opengrow
```

Working directory 同：

```text
/home/xinyi990801/opengrow
```

### WSGI configuration file

点开 WSGI 文件，全部替换为：

```python
import os
import sys

path = "/home/xinyi990801/opengrow"
if path not in sys.path:
    sys.path.insert(0, path)

os.environ["DJANGO_SETTINGS_MODULE"] = "opengrow.settings"
os.environ["OPENGROW_DEBUG"] = "1"
os.environ["OPENGROW_HOSTS"] = "xinyi990801.pythonanywhere.com"
os.environ["OPENGROW_TRUSTED_ORIGINS"] = "https://xinyi990801.pythonanywhere.com"
os.environ["OPENGROW_GUEST_MODE"] = "0"

from django.core.wsgi import get_wsgi_application
application = get_wsgi_application()
```

### Static files

新增一条：

- URL：`/static/`
- Directory：`/home/xinyi990801/opengrow/staticfiles`

### Virtualenv

留空（依赖已用 `pip3 install --user` 装到用户环境）。

然后点 **Reload**。

## 4. 验收

打开：

```text
https://xinyi990801.pythonanywhere.com/
```

登录：

```text
demo / OpenGrow2026
```

如果报错，把 Web 页面的 **Error log** 最后 30 行发我。
