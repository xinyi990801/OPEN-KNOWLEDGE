"""Per-method batch recipe, ratio and safe use. Amounts are home-scale references."""
from __future__ import annotations

SCALE_BATCH = {"1-2": "20L", "3": "30L", "3-5": "60L", "6-10": "100L", "10+": "150L"}


def for_method(key, setup="pot", scale="3"):
    batch = SCALE_BATCH.get(scale, "30L")
    if key == "box":
        liters = {"20L": (12, 4), "30L": (18, 6), "60L": (35, 12), "100L": (60, 20), "150L": (90, 30)}.get(batch, (18, 6))
        carbon, nitrogen = liters
        return {"batch": f"{batch} 家庭通气箱：碳料 {carbon}L + 氮料 {nitrogen}L（约 3:1 体积）",
                "ratio": "碳料 : 氮料 ≈ 3 : 1（体积）",
                "usage_title": "拌土作基肥 / 盆面浅覆盖",
                "usage_steps": ["与盆土约 1:9–1:10 混匀，放根系下方或周围；", "不直接贴根；定植/播种后浇透水。"]}
    if key == "berkeley":
        return {"batch": "约 1m³ 堆体（院子/农地，1.5m×1.5m 空间）",
                "ratio": "碳氮比约 25–30:1；干料:湿料体积约 2–3:1",
                "usage_title": "混入种植土 / 作基肥",
                "usage_steps": ["充分腐熟后每㎡ 2–4kg，翻入 10–20cm；", "不直接贴根；院子/农地使用。"]}
    if key == "worm":
        return {"batch": "20–30L 蚯蚓箱：垫料装到 2/3，蚯蚓 0.5–1kg；厨余每周约 1–2L",
                "ratio": "垫料:厨余按体积约 3:1，厨余少量埋入",
                "usage_title": "蚓粪拌土 / 覆盖",
                "usage_steps": ["收集蚓粪，与盆土约 1:9–1:10 混匀；", "作追肥时盆面浅覆盖 100–200g/盆。"]}
    if key == "worm-tower":
        return {"batch": "1 个蚯蚓塔，埋在院子/小院；每次厨余约 1–2L",
                "ratio": "厨余:干料覆盖约 3:1，少量多次",
                "usage_title": "塔边取蚓粪 / 改良土壤",
                "usage_steps": ["厨余埋入塔内，表面用干料覆盖；", "取周边蚓粪拌土，不直接接触根。"]}
    if key == "worm-bathtub":
        return {"batch": "1 个浴缸/大箱：垫料 50–100L，蚯蚓 0.5–1kg",
                "ratio": "垫料装 2/3，厨余分侧少量投喂",
                "usage_title": "蚓粪作基肥",
                "usage_steps": ["分侧投料，避免一次太多；", "蚓粪与土混匀后使用。"]}
    if key == "bokashi":
        return {"batch": "5–10L 密封桶：发酵麸 0.5–1kg，厨余装到 1/2–2/3",
                "ratio": "每层厨余薄撒发酵麸；厨余:麸按产品说明",
                "usage_title": "埋土/进堆肥继续分解（不是直接当肥）",
                "usage_steps": ["发酵 2–4 周后埋入土中或进堆肥；", "不要直接拌根；不是最终腐熟。"]}
    if key == "enzymes":
        if batch in ("20L", "30L"):
            water, sugar, waste = "2.5L", "0.25kg", "0.75kg"
        else:
            water, sugar, waste = "5L", "0.5kg", "1.5kg"
        return {"batch": f"密封桶 5–10L：水 {water} + 红糖 {sugar} + 厨余 {waste}",
                "ratio": "红糖 : 厨余 : 水 ≈ 1 : 3 : 10（重量）",
                "usage_title": "稀释后浇灌/喷施（不是堆肥）",
                "usage_steps": ["发酵约 3 个月，前 1 个月每天放气；", "取清液按约 1:100–1:500 稀释，先小面积试；", "不能替代成熟堆肥，不直接翻入土。"]}
    if key == "compost-tea":
        return {"batch": "5L 水 + 0.5–1L 成熟细堆肥，气泵持续曝气",
                "ratio": "堆肥 : 水 ≈ 1 : 5–10",
                "usage_title": "稀释后浇灌/叶面（6–8 小时内用完）",
                "usage_steps": ["用成熟堆肥，不用生堆肥；", "曝气 6–8 小时内用完；先小面积试。"]}
    if key == "biofertilizer":
        return {"batch": "课程配方，不建议作为家庭首批食用作物方案",
                "ratio": "课程配方；涉及新鲜粪肥，病原风险高",
                "usage_title": "不建议首次使用",
                "usage_steps": ["先按课程和当地规范核实；", "不用于生食叶菜。"]}
    return {"batch": "", "ratio": "", "usage_title": "", "usage_steps": []}


VISUALS = {
    "box": {
        "bar": [{"label": "碳料", "value": 3, "cls": "carbon"}, {"label": "氮料", "value": 1, "cls": "nitrogen"}],
        "timeline": ["第 0 周 配比装箱", "第 1 周 检查湿度", "第 2 周 翻堆", "第 4 周 检查熟化", "第 6 周 使用"],
        "tip": "像拧过的海绵；太湿加干料，太臭先翻堆加碳料。",
    },
    "berkeley": {
        "bar": [{"label": "干料", "value": 3, "cls": "carbon"}, {"label": "湿料", "value": 1, "cls": "nitrogen"}],
        "timeline": ["第 0 天 建堆", "第 3 天 第一次翻堆", "第 7 天 第二次翻堆", "第 18 天 热阶段结束", "之后继续熟化"],
        "tip": "需要院子/农地和至少 1m³ 堆体；太小难保温。",
    },
    "worm": {
        "bar": [{"label": "垫料", "value": 3, "cls": "carbon"}, {"label": "厨余", "value": 1, "cls": "nitrogen"}],
        "timeline": ["第 0 周 铺垫料放蚯蚓", "每周 少量投喂", "2–4 个月 收蚓粪", "持续运行"],
        "tip": "厨余切小、埋入；不要放肉、油、盐和柑橘类大量。",
    },
    "enzymes": {
        "bar": [{"label": "红糖", "value": 1, "cls": "sugar"}, {"label": "厨余", "value": 3, "cls": "nitrogen"}, {"label": "水", "value": 10, "cls": "water"}],
        "timeline": ["第 0 天 糖水化开", "第 1 个月 每天放气", "第 3 个月 取清液", "稀释 1:100–1:500 使用"],
        "tip": "这是液体发酵，不是堆肥；不能替代成熟堆肥。",
    },
    "compost-tea": {
        "bar": [{"label": "成熟堆肥", "value": 1, "cls": "carbon"}, {"label": "水", "value": 8, "cls": "water"}],
        "timeline": ["开始 曝气", "6–8 小时内 用完", "先小面积试"],
        "tip": "只用成熟堆肥；没有气泵容易缺氧。",
    },
    "bokashi": {
        "bar": [{"label": "厨余", "value": 2, "cls": "nitrogen"}, {"label": "发酵麸", "value": 1, "cls": "carbon"}],
        "timeline": ["第 0 天 分层装桶", "第 2 周 发酵完成", "埋土/进堆肥 继续分解"],
        "tip": "波卡西是预处理，不是最终腐熟。",
    },
}


def visual_for(key):
    return VISUALS.get(key, {})
