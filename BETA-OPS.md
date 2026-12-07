# 公测运营入口

内部统计页：`/ops/stats/`（仅 staff 可见）

运营账号 `beta-ops` 的密码**不在仓库中保存**。首次创建时由部署者提供一次性强密码：

```bash
cd ~/opengrow
python3.12 manage.py prepare_public_beta --password '一次性强密码'
```

之后不要重复运行，避免覆盖轮换后的密码。需要改密码：

```bash
python3.12 manage.py changepassword beta-ops
```

数据库备份：

```bash
cd ~/opengrow
python3.12 manage.py backup_db --keep-days 14
```

匿名统计清理：

```bash
python3.12 manage.py purge_analytics --days 90
```

备份文件在 `~/opengrow/backups/`。PythonAnywhere 免费账户不支持定时任务，需要定期手动执行或升级账户。
