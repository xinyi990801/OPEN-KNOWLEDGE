# 首批资料来源与采集计划

机读入口和资料候选见 `data/sources.json`。资料索引与平台入口分开计数。

| 顺序 | 作物与任务 | 来源 |
| --- | --- | --- |
| 已整理样本 | 生菜。对照茬口、育苗、定植和采收段落，拆分京郊平原与山区 | [北京市农业技术推广站](https://nyncj.beijing.gov.cn/nyj/zwgk/ztgk/nyjstgqk/744058094/index.html) |
| 1 | 生菜。核对 DB34/T 5085-2025 的标准状态及正文授权，取得正文后录入 | [全国标准信息公共服务平台](https://std.samr.gov.cn/db/search/stdDBDetailedCNF?id=30D0D7B603EA93A5E06397BE0A0ADB9E) |
| 2 | 黄瓜。区分温室与塑料大棚、平原与冷凉区，优先提取适用条件及定植窗口 | [北京春茬设施黄瓜指导](https://nyncj.beijing.gov.cn/nyj/zwgk/ztgk/nyjstgqk/743929234/index.html) |
| 3 | 大白菜。复核 DB1301/T 511-2024 的适用范围、当前状态、全文授权 | [石家庄地方技术规程 PDF](https://scjg.sjz.gov.cn/attachments/1/202404/02/DB1301_T%20511-2024%20%E6%98%A5%E5%AD%A3%E5%A4%A7%E7%99%BD%E8%8F%9C%E9%9C%B2%E5%9C%B0%E6%A0%BD%E5%9F%B9%E6%8A%80%E6%9C%AF%E8%A7%84%E7%A8%8B20240402094430537.pdf?sid=) |
| 4 | 番茄、辣椒。将设施类型与生育阶段拆到协议层 | [北京春大棚瓜果类指导](https://nyncj.beijing.gov.cn/nyj/zwgk/ztgk/nyjstgqk/326134823/index.html) |
| 5 | 小白菜、菠菜、白萝卜、四季豆。分作物核对专门规程和分区意见，注明年度 | [湖北秋播意见](https://nyt.hubei.gov.cn/bmdt/yw/ywtz/sscbgs_9006/202108/t20210806_3682891.shtml) · [夏季蔬菜指导](https://nyncw.sh.gov.cn/ncpaqnybz/20240717/8e54edb494c448f09859a575f905a3f3.html) |
| 6 | 空心菜。通过国家和地方标准目录、各省农技部门搜索空心菜与蕹菜的地域规程 | [全国标准信息公共服务平台](https://std.samr.gov.cn/) · [种植业管理司](https://zzys.moa.gov.cn/) |

批次处理顺序为发现、索引、合法获取、解析、字段提取、章节定位、标准状态检查、冲突整理与审核。操作者应为每个地区和品种分别保留原始值和单位。实际完成数量按审核状态统计。

开放社区参考采用 [OpenFarm](https://github.com/openfarmcc/openfarm) 与 [Growstuff](https://www.growstuff.org/) 的资料组织和贡献形式。导入内容前需分别核实各数据集的授权。

## 中国种植地图行政区划（2026-11-29）

- 来源：阿里云 DataV.Geo Atlas，接口 `https://geo.datav.aliyun.com/areas_v3/bound/`。
- 本地缓存：`data/geo/*_full.json`（363 个文件），索引 `data/geo/regions-index.json`，来源说明 `data/geo/SOURCE.json`。
- 覆盖：34 省级 / 363 市级 / 2,840 县级；边界用于地区探索和知识索引，不是测绘或审图成果，正式上线前按官方最新区划复核。
- 数据库：`GeoDataset` key `datav-geoatlas`；`GeoRegion` 由 `python manage.py seed_geo_atlas` 导入。
- 地图底图：MapLibre GL JS 4.7.1 本地 vendor；当前使用低饱和背景 + 真实行政边界，不接第三方地形/卫星底图。
