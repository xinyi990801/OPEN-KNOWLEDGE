# 知耕 OpenGrow

身土不二，因地适种。知耕是一套可持续维护的中国开放式种植知识库。本站使用 Django 和 OGP 1.0。正式部署使用 PostgreSQL，开发预览也可使用 SQLite。

## 本地运行

需要 Python 3.12 和 uv。将终端切换到本项目目录后执行。

```sh
uv sync --locked
uv run python manage.py migrate
uv run python manage.py seed_opengrow
uv run python manage.py runserver 127.0.0.1:8766
```

访问 [本地应用](http://127.0.0.1:8766/)；使用页面注册功能进入个人工作区。运行 `uv run python manage.py createsuperuser` 后可进入 [资料工作台](http://127.0.0.1:8766/manage/intake/) 及 [管理后台](http://127.0.0.1:8766/admin/)。

首次部署时，生产复制 `.env.production.example` 为 `.env.production` 并填写连接配置、强随机密钥与 HTTPS 域名；本地开发可复制 `.env.example` 为 `.env` 并显式设置 `OPENGROW_DEBUG=1`，生产必须保持 `0`。生产 Gunicorn 示例使用 `--env-file .env.production`。先用 `uv run --env-file .env python manage.py migrate` 建库，再按需运行 `seed_opengrow` 及 `collectstatic --noinput`。生产进程可通过 `uv run --env-file .env gunicorn opengrow.wsgi:application` 启动，并接入 HTTPS 反向代理。种子导入可重复执行，保留已有记录。本站尚未部署到公网。

## 可用功能

- 53 个基础作物档案，10 个重点作物。支持名称、别名、类别检索和地区筛选。
- 科证法、自种法、补充法使用共同的 OGP 结构。两份北京结球生菜地域样本共享一个官方指导来源，均处于待农业专业审核状态。
- 后台来源索引、授权记录、合法原文录入、HTML/PDF/TXT/Markdown 解析、重试日志和工作台原文对照。结构化录入要求提供字段级来源和定位。
- 注册登录、收藏、自种法复制与编辑、私密和公开设置、田间记录、补充审核、新版本及历史差异。
- OGP JSON、CSV、Obsidian Markdown 导出，以及只读预览、冲突报告、手动导入。

## 资料采集与 Obsidian

以已有来源标识批量录入有权保存的文件。任务落库后可以在后台处理，或由命令行运行。

```sh
uv run python manage.py intake_sources --source beijing-lettuce --authorized /path/to/allowed.html
uv run python manage.py intake_sources --parse
uv run python manage.py intake_sources --retry
```

Obsidian 的导入预览会读取指定目录下的 Markdown 属性。只识别含 `type: crop`、`type: source` 或 `type: protocol` 的记录，正文、双链、Bases 和原笔记保留在原处。格式示例见 [Obsidian 导入约定](docs/OBSIDIAN.md)。

```sh
uv run python manage.py import_knowledge '/path/to/知耕 OpenGrow' --owner YOUR_USERNAME
uv run python manage.py import_knowledge '/path/to/知耕 OpenGrow' --owner YOUR_USERNAME --apply --report /path/to/new-report.json
```

## 验证

```sh
uv run python manage.py test opengrow
uv run python manage.py makemigrations --check --dry-run
uv run python manage.py collectstatic --noinput
```

详见 [产品需求](PRD.md)、[架构](ARCHITECTURE.md)、[数据库](DATABASE.md)、[资料采集计划](DATA_SOURCES.md)、[开发任务](TODO.md) 与 [演示流程](DEMO.md)。

## 作物生产内容

`data/crop-production.json` 为 53 个作物的科属、亲缘、生产流程、出处和低碳记录要点。作物页可按科、属、学名、中文作物名和别名检索。三种种植法中，自种法试种内容供用户填报。已整理的协议样本继续通过 OGP 保存。

交接包内的 Obsidian 知识库同时保存协同整理的更多地区协议。应用的初始化命令只写入基础示例；需导入其他协议时先读知识库的导入约定并运行预览。

从作物详情页的自种法入口可以新建当前作物的试种草稿。登录后确认地块和步骤，再保存为自己的版本。预填内容是计划，实际操作与产量通过「记录实践」填写。

## 自种法采收与购买

在「我的种植法」打开一个自己的方案版本，记录真实实践，再点「记录实际采收」。本批采收可以私下保存，也可以填写商品名、公开交付地区、单价和出售数量后上架。初始数据不含商品。

买家在「当季采收」登录下单。种植者从「我的订单」确认并填写交付安排，双方线下结算，交付后由种植者标记完成。订单预占库存，取消返还库存。私密实践、买家联系方式及具体交付安排分别按其可见范围保存。

## 园艺、学生与研学活动

运行 `uv run python manage.py migrate` 和 `uv run python manage.py seed_learning`，将首批活动加入已有作物库。可按人群在作物库筛选，也可在作物详情查看活动目标、步骤和记录项。重新初始化活动不会覆盖已有活动。

## 浙江阳台地图选种

首次搭建时运行 `uv run python manage.py seed_opengrow` 加入基础作物。首页「从浙江地图选点」及 `/balcony/` 可按浙江市级选点、开始月份、直射光、空间和个人偏好匹配首批阳台作物。示意图用于选点。当前月份窗口是浙江初版试种参考，尚未使用市县级气象或街道定位。方案汇集播栽、养护、采收和病虫害处理；可保存为个人试种草稿。


## 阳台园艺与农场

从首页「选择阳台或农场」进入。阳台可以从浙江示例地图选点，把城市预填到自己的种植地点。农场可以按实际省市建立地块，按作物查询本行政区的公开资料，或从作物档案建个人草稿。匹配结果需人工确认设施、品种及农时。

每茬固定采用一个个人种植法版本。可记录堆肥、物理防治、生物防治、化学防治或发酵液观察。记录化学用药时按实际标签填写登记号和最早采收日。周期页面接通实践、实际采收和现有上架流程。地点和周期只对本人可见。应用当前没有根据种植做法自动认定或展示有机认证。
