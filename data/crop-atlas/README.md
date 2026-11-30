# 知耕作物插画资源库（V4）

长期维护的 253 种作物插画登记表。当前：51 张已交付草稿（V4 26 + batch-01 11），195 种待补，5 条名称/形态复核。

- `crop-art-manifest.json`：唯一事实来源，每行含 `key`、名称、分类、学名、绘图说明、目标路径、状态、生成提示词。
- `generation-batches.json`：224 个待绘制的批次与逐项提示词。
- `253种作物逐项绘制说明.md`：逐项绘图规格。
- `crop-art-manifest.csv`：表格版，便于审阅。

## 状态

- `illustrated_draft`：已有独立水彩草稿（不是专业鉴定图）。
- `pending`：有绘图说明，图片未生成；页面显示「插画待补」。
- `review_required`：名称/学名待核对；当前三条已核对，等待独立插画。

## 规则

1. 不得用其他物种图片或通用幼苗图冒充具体物种。
2. 每个新批次用 `scripts/import_crop_art_batch.py` 入库，不要手工改路径。
2. 新增图片必须放进 `opengrow/static/field-atlas/watercolor/<key>.webp`。
3. 修改 manifest 后运行 `python scripts/rebuild_crop_atlas_css.py` 重建 CSS。
4. 图片和学名都要经过人工核对；插画不是鉴定依据。
5. 原作物 ID、路由、协议关联不因换图而改。
