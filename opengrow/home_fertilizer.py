"""阳台/小院优先使用成熟堆肥和自制肥料的执行方案。

不篡改来源原文；来源里的通用追肥写法保留，但执行时优先给自制替代。
"""
from __future__ import annotations

from .plan_guides import CATEGORY_GROUP, guide_for


def for_crop(crop):
    group = CATEGORY_GROUP.get(crop.category, "leafy")
    if group == "fruiting":
        base = "上盆/定植前：每盆拌入 1–2L 成熟堆肥（约盆土 10%），与土混匀，不直接贴根；地栽每㎡ 2–4kg，翻入 10–20cm。"
        top = "开花/结果期：每 2–4 周沿盆边浅覆盖 100–200g/盆成熟堆肥；需要液体时用成熟堆肥浸出液（堆肥:水约 1:10）或蚯蚓粪少量，先在一盆试。"
        avoid = "结果期不要为了催果额外买高钾化肥；先看叶色、坐果和土壤湿度，宁可少施。"
    elif group == "root":
        base = "整地/装盆时：每盆 0.5–1L 成熟堆肥与土充分混匀；地栽每㎡ 2–3kg，翻入 10–15cm。"
        top = "根菜重点在整地，不追求多次追肥；生长期如需补，用少量成熟堆肥浅覆盖或稀释浸出液，避免高氮。"
        avoid = "根菜不要用未腐熟粪肥或高氮肥，容易分叉、徒长；尽量不买化肥。"
    elif group == "flower":
        base = "上盆/定植前：每盆 0.5–1L 成熟堆肥，与盆土约 1:9–1:10 混匀。"
        top = "生长期每 3–4 周沿盆边浅覆盖 100–150g/盆成熟堆肥；现蕾后减少氮，用成熟堆肥浸出液少量补，不追求大肥。"
        avoid = "不要用高氮化肥催长，容易只长叶不开花；尽量用成熟堆肥/蚯蚓粪替代。"
    elif group == "legume":
        base = "播种前：每盆 0.5–1L 成熟堆肥混土；地栽每㎡ 2–3kg。豆科自身固氮，底肥不需要多。"
        top = "苗期少氮；开花结荚期用少量成熟堆肥浅覆盖或浸出液，保持均匀水分。"
        avoid = "不要额外买高氮肥，苗期氮多只长叶；优先用成熟堆肥，根瘤菌比化肥更重要。"
    else:
        base = "上盆/定植前：每盆 0.5–1L 成熟堆肥（约盆土 5–10%），与土混匀；地栽每㎡ 2–4kg，翻入 10–20cm。"
        top = "生长期每 2–4 周沿盆边浅覆盖 100–200g/盆成熟堆肥；需要液体时用成熟堆肥浸出液（堆肥:水约 1:10），先小面积试。"
        avoid = "尽量不买化肥；先观察叶色和长势，少量多次，不盲目加量。"
    guide = guide_for(crop)
    return {
        "base": base,
        "top": top,
        "avoid": avoid,
        "warning": "只用充分腐熟的堆肥；未腐熟堆肥、生粪和厨余酵素不能直接当肥。自制肥料不是越多越好，先在一盆试。",
        "guide_group": group,
        "pot": guide.get("potText", "标准盆"),
    }


def rewrite_care(care):
    """Display a home-fertilizer execution version; keep original in a details block."""
    import re
    if not care:
        return care
    parts = re.split(r"(?<=[。；])", care)
    kept = []
    removed = False
    for part in parts:
        if not part.strip():
            continue
        if "肥" in part and any(word in part for word in ("施", "稀释", "追", "化肥", "营养液")):
            removed = True
            continue
        kept.append(part.strip())
    text = "".join(kept)
    if removed:
        text = text.rstrip("；。") + "。施肥：按上方自制肥料方案用成熟堆肥/堆肥浸出液，不另行购买化肥。"
    return text
