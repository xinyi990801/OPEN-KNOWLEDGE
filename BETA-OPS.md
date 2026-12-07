# 公测运营入口

内部统计页：`/ops/stats/`（仅 staff 可见）

内部运营账号（不在公开页面展示）：

```text
beta-ops / OpenGrow-Beta-2026
```

上线后建议修改密码：

```bash
cd ~/opengrow
python3.12 manage.py changepassword beta-ops
```

数据库备份：

```bash
cd ~/opengrow
python3.12 manage.py backup_db --keep-days 14
```

备份文件在 `~/opengrow/backups/`。PythonAnywhere 免费账户不支持定时任务，需要定期手动执行或升级账户。
