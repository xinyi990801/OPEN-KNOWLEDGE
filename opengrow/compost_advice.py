# -*- coding: utf-8 -*-
"""按作物、阶段、规模和连作次数给出堆肥建议、用量与预算。"""
from .compost_guides import METHODS

POT_COUNT = {"1-2": 2, "3": 3, "3-5": 4, "6-10": 8, "10+": 12}
SCALE_LABELS = {
    "1-2": "1–2 盆（窗台起步）",
    "3-5": "3–5 盆（小阳台）",
    "6-10": "6–10 盆（阳台/小院）",
    "10+": "10 盆以上或 1㎡ 以上",
}
STAGE_LABELS = {
    "planning": "想种，但还没种/正在准备",
    "seed": "播种/育苗",
    "transplant": "刚定植",
    "flower": "开花期",
    "fruit": "结果/采收期",
    "empty": "收完/空茬",
}
SEASON_LABELS = {
    "new": "新土第一茬",
    "second": "同一块土第二茬",
    "third": "连续第三茬以上",
}


def _money_range(low, high):
    return f"约 {low}–{high} 元"


def recommend(crop, stage, scale, season):
    pots = POT_COUNT.get(scale, 4)
    scale_label = SCALE_LABELS.get(scale, "3–5 盆")
    stage_label = STAGE_LABELS.get(stage, "生长期")
    season_label = SEASON_LABELS.get(season, "新土第一茬")
    name = crop.name

    if stage in ("flower", "fruit"):
        method_key = "use"
        method = METHODS["box"]  # 仅用于借出成本/链接时替代
        kg_low = round(pots * 0.1, 1)
        kg_high = round(pots * 0.2, 1)
        amount = f"每盆 100–200g，约 {pots} 盆合计 {kg_low}–{kg_high}kg；盆面浅覆盖 1–2cm，不翻土。"
        budget = _money_range(max(10, int(kg_low * 2)), max(20, int(kg_high * 5))) + "（购买成熟堆肥，按 2–5 元/kg 估）"
        why = f"{name}正在{stage_label}，根系和花器敏感：不要翻土、不要用未腐熟堆肥或高氮肥。用成熟堆肥浅覆盖或稀释液，补钾钙、稳水分。"
        stage_note = "开花/结果期以“稳”为主：少量、成熟、均匀；不要为了富土大翻动。"
        next_batch = "下一茬前再制作堆肥；这一茬先用成熟堆肥。"
    elif stage == "empty":
        if scale == "1-2":
            method_key, batch = "worm", "20L 左右的蚯蚓箱 / 小堆肥桶"
        elif scale == "3-5":
            method_key, batch = "box", "60L 家庭通气堆肥箱"
        elif scale == "6-10":
            method_key, batch = "box", "100–150L 家庭通气堆肥箱（或两个 60L 箱）"
        else:
            method_key, batch = "berkeley", "约 1m³ 伯克利热堆肥（或 2–3 个 100L 箱）"
        method = METHODS[method_key]
        amount = f"建议做 {batch}；可服务于 {scale_label} 下一茬的基肥。"
        budget = method.get("cost", "见详情页设备清单")
        why = f"现在是空茬，适合把{name}的残体、干叶和果蔬边角料做成下一茬的成熟堆肥。"
        stage_note = "空茬是做堆肥的窗口；先做熟，下一茬再用。"
        next_batch = "按上面批量做，熟化后再用；不要直接把生厨余翻进盆。"
    else:  # seed / transplant / planning
        method_key = "use"
        method = METHODS["box"]
        liters_low = round(pots * 0.5, 1)
        liters_high = round(pots * 1.0, 1)
        amount = f"每盆拌入 0.5–1L 成熟堆肥（约盆土体积 5–10%）；{pots} 盆合计约 {liters_low}–{liters_high}L。"
        budget = _money_range(max(15, int(liters_low * 2)), max(30, int(liters_high * 5))) + "（购买成熟堆肥，按 2–5 元/L 估）"
        if stage == "planning":
            why = f"{name}还没种：先别急着买苗。先把排水、土和种植方式定下来，用成熟堆肥改土/配基质；自制堆肥赶不上就先买成品，或留给下一茬。"
            stage_note = "还没种是准备阶段：先改土、定容器/地块，再决定播期；不要为了赶种把生堆肥埋进土。"
            next_batch = "现在开始做堆肥可以作为下一茬的基肥；本茬先用成熟堆肥或成品。"
        else:
            why = f"{name}在{stage_label}，用充分腐熟的堆肥做基肥，改善保水和缓苗；未腐熟会烧根。"
            stage_note = "定植/育苗期只使用成熟堆肥，少量混匀，不接触根系。"
            next_batch = "如果手头没有成熟堆肥，先买成品；自制留给下一茬。"

    if season == "third":
        season_warning = "连续第三茬以上：同种/同科连作风险很高。建议换科轮作、换部分土或做土壤检测；不要只靠加堆肥解决。"
    elif season == "second":
        season_warning = "同一块土第二茬：土传病害和缺素风险上升。建议换科轮作、补充成熟堆肥、观察根和叶；不要重复用同一套土。"
    else:
        season_warning = ""

    element_mode = method_key if stage == "empty" else "use"
    elements = element_focus(crop, stage, element_mode)
    if stage in ("flower", "fruit"):
        element_intro = f"{name}{stage_label}最需要 " + "、".join(item["name"] for item in elements[:3]) + "；堆肥以成熟、低氮、稳钾钙为主。"
    elif stage == "empty":
        element_intro = f"{name}空茬，适合把下一茬需要的 " + "、".join(item["name"] for item in elements[:3]) + " 提前做进堆肥。"
    elif stage == "planning":
        element_intro = f"{name}还没种，先把 " + "、".join(item["name"] for item in elements[:3]) + " 做进土/堆肥里。"
    else:
        element_intro = f"{name}{stage_label}优先补 " + "、".join(item["name"] for item in elements[:3]) + "，用成熟堆肥少量作基肥。"

    return {
        "method_key": method_key,
        "elements": elements,
        "element_intro": element_intro,
        "method": method,
        "method_title": METHODS[method_key]["title"] if method_key in METHODS else "成熟堆肥",
        "amount": amount,
        "budget": budget,
        "why": why,
        "stage_note": stage_note,
        "next_batch": next_batch,
        "season_warning": season_warning,
        "pots": pots,
        "scale_label": scale_label,
        "stage_label": stage_label,
        "season_label": season_label,
    }


ELEMENT_MATERIALS = {
    "N": {"material": "豆粕、绿料、成熟粪肥", "batch": "占绿料一部分，堆肥每 100L 不必额外加", "pot": "花期/果期不额外补氮", "caution": "氮过多会徒长、抑制钙吸收"},
    "P": {"material": "鸟粪、骨粉（少量、腐熟）", "batch": "每 100L 堆肥 0.2–0.5kg", "pot": "每盆 3–5g，拌土不接触根", "caution": "鸟粪氮也高，必须腐熟"},
    "K": {"material": "草木灰、硫酸钾（少量）", "batch": "每 100L 堆肥 0.2–0.5kg", "pot": "优先混入堆肥，不直接撒盆面", "caution": "草木灰碱性；近期加过石灰就停"},
    "Ca": {"material": "蛋壳粉、石灰石粉（慢）", "batch": "每 100L 堆肥 0.5–1kg", "pot": "每盆 5–10g 拌土", "caution": "起效慢，不能救急；pH 高时慎用"},
    "Mg": {"material": "白云石粉、泻盐（少量）", "batch": "每 100L 堆肥 0.2–0.5kg", "pot": "少量，按说明", "caution": "会抬高 pH；喜酸作物慎用"},
    "S": {"material": "含硫有机肥、石膏（少量）", "batch": "少量，按来源说明", "pot": "一般不缺，不盲目加", "caution": "过量会酸化"},
    "Fe": {"material": "堆肥一般不足；先调 pH", "batch": "不靠堆肥补铁", "pot": "pH 高时先调酸/用螯合铁", "caution": "碱性土易缺铁"},
    "B": {"material": "硼砂（极少量）", "batch": "不建议自行加", "pot": "不建议自行加", "caution": "过量毒害比缺硼更常见"},
}

STAGE_ORDER = {
    "flower": ["K", "Ca", "Mg"],
    "fruit": ["K", "Ca", "Mg"],
    "transplant": ["N", "P", "Ca", "K"],
    "seed": ["N", "P", "Ca"],
    "planning": ["N", "P", "K", "Ca", "Mg"],
    "empty": ["N", "P", "K", "Ca", "Mg"],
}


def element_focus(crop, stage, mode):
    profile = getattr(crop, "nutrient_profile", None)
    if not profile:
        return []
    by_symbol = {item.get("symbol"): item for item in profile.elements}
    order = STAGE_ORDER.get(stage, ["N", "P", "K", "Ca", "Mg"])
    result = []
    for symbol in order:
        item = by_symbol.get(symbol)
        if not item:
            continue
        material = ELEMENT_MATERIALS.get(symbol, {})
        amount = material.get("batch", "") if mode != "use" else material.get("pot", "")
        result.append({
            "symbol": symbol, "name": item.get("name", symbol), "demand": item.get("demand", ""),
            "role": item.get("role", ""), "symptom": item.get("symptom", ""),
            "material": material.get("material", ""), "amount": amount,
            "caution": material.get("caution", ""),
        })
    return result[:4]

SETUP_LABELS = {"pot": "盆", "planter": "种植槽", "row1": "一行", "row2": "两行", "row3": "三行", "ground": "直接种地上/小院"}
_SCALE_LABELS = {
    "pot": {"1-2": "1–2 盆", "3": "3 盆（固定）", "3-5": "3–5 盆", "6-10": "6–10 盆", "10+": "10 盆以上"},
    "planter": {"1-2": "1 个槽", "3": "3 个槽", "3-5": "2–3 个槽", "6-10": "4–6 个槽", "10+": "7 个槽以上"},
    "ground": {"1-2": "1㎡ 以内", "3": "3㎡", "3-5": "1–3㎡", "6-10": "3–10㎡", "10+": "10㎡ 以上"},
}
_SCALE_LABELS["row1"] = {"1-2": "约 6 棵", "3": "约 12 棵", "3-5": "约 20 棵", "6-10": "约 30 棵", "10+": "更多"}
_SCALE_LABELS["row2"] = {"1-2": "约 12 棵", "3": "约 24 棵", "3-5": "约 40 棵", "6-10": "约 60 棵", "10+": "更多"}
_SCALE_LABELS["row3"] = {"1-2": "约 18 棵", "3": "约 36 棵", "3-5": "约 60 棵", "6-10": "约 90 棵", "10+": "更多"}
_GROUND_AREA = {"1-2": 1, "3": 3, "3-5": 3, "6-10": 6, "10+": 10}
_PLANTER_SLOTS = {"1-2": 1, "3": 3, "3-5": 3, "6-10": 5, "10+": 7}


def scale_options(setup):
    labels = _SCALE_LABELS.get(setup, _SCALE_LABELS["pot"])
    return [(key, labels[key]) for key in ("1-2", "3", "3-5", "6-10", "10+")]


def recommend_setup(crop, stage, scale, season, setup="pot"):
    base = recommend(crop, stage, scale, season)
    setup = setup if setup in SETUP_LABELS else "pot"
    base["setup"] = setup
    base["setup_label"] = SETUP_LABELS[setup]
    base["scale_label"] = _SCALE_LABELS[setup].get(scale, base["scale_label"])
    base["usage"] = usage_for(crop, stage, setup, scale)

    if stage == "planning":
        if setup == "pot":
            if scale == "3":
                method_key, batch, prep = "box", "30L 家庭通气堆肥箱", "碳料 18L + 氮料 6L（约 3:1）"
            elif scale in ("1-2",):
                method_key, batch, prep = "worm", "20L 蚯蚓箱或小堆肥桶", "垫料 10–15L + 蚯蚓 0.25–0.5kg"
            elif scale == "3-5":
                method_key, batch, prep = "box", "60L 家庭通气堆肥箱", "碳料 30–35L + 氮料 10–12L"
            else:
                method_key, batch, prep = "box", "100–150L 家庭通气堆肥箱（或两个 60L）", "按 3:1 配碳氮料"
        elif setup == "planter":
            method_key, batch, prep = "box", "60L 家庭通气堆肥箱（或一个种植槽旁的堆肥桶）", "碳料 30–35L + 氮料 10–12L"
        else:
            if scale in ("1-2", "3"):
                method_key, batch, prep = "box", "60–100L 家庭通气堆肥箱", "碳料 30–35L + 氮料 10–12L"
            elif scale in ("3-5",):
                method_key, batch, prep = "box", "100–150L 家庭通气堆肥箱", "按 3:1 配碳氮料"
            else:
                method_key, batch, prep = "berkeley", "约 1m³ 伯克利热堆肥", "约 1m³ 总量，按 25–30:1 配碳氮"
        method = METHODS[method_key]
        base.update({
            "method_key": method_key,
            "method": method,
            "method_title": method["title"],
            "amount": f"做 {batch}：{prep}；熟化约 4 周以上。",
            "budget": method.get("cost", "见详情页设备清单"),
            "why": f"{crop.name}还没种，时间允许就先把堆肥做起来：厨余/干叶变成下一茬的基肥，比现买更主动。注意熟化需要数周到数月，赶不上播种就先买成熟堆肥。",
            "stage_note": "准备期先做堆肥；不赶趟就买成品，不要把生堆肥直接下土。",
            "next_batch": "堆肥熟化后整地/拌土作基肥；赶不上就买成熟堆肥，成品留给下一茬。",
        })
        base["usage"] = usage_for(crop, stage, setup, scale)
        return base

    if setup == "pot":
        base["quantity_note"] = "按盆计算；每盆的土量和堆肥量见上面。"
        return base

    if setup == "planter":
        slots = _PLANTER_SLOTS.get(scale, 3)
        if stage in ("flower", "fruit"):
            liters_low, liters_high = slots * 2, slots * 4
            base["amount"] = f"每个种植槽 2–4L 成熟堆肥，盆面浅覆盖 1–2cm；共 {slots} 个槽，约 {liters_low}–{liters_high}L。"
            base["budget"] = _money_range(max(10, liters_low * 2), max(20, liters_high * 5)) + "（购买成熟堆肥，按 2–5 元/L 估）"
            base["why"] += " 种植槽同样不要翻动根系，沿槽边浅覆盖。"
        else:
            liters_low, liters_high = slots * 2, slots * 6
            base["amount"] = f"每个槽拌入 2–6L 成熟堆肥（约槽土体积 5–10%）；共 {slots} 个槽，约 {liters_low}–{liters_high}L。"
            base["budget"] = _money_range(max(15, liters_low * 2), max(30, liters_high * 5)) + "（购买成熟堆肥，按 2–5 元/L 估）"
        base["quantity_note"] = "种植槽要确认底部排水和阳台承重；湿土很重。"
        return base

    area = _GROUND_AREA.get(scale, 3)
    kg_low, kg_high = area * 2, area * 4
    if stage in ("flower", "fruit"):
        base["amount"] = f"每㎡ 2–4kg 成熟堆肥，浅覆盖不翻根；{area}㎡ 约 {kg_low}–{kg_high}kg。"
    else:
        base["amount"] = f"每㎡ 2–4kg 成熟堆肥，翻入 10–20cm 土层；{area}㎡ 约 {kg_low}–{kg_high}kg。"
    base["budget"] = _money_range(max(20, kg_low * 2), max(40, kg_high * 5)) + "（购买成熟堆肥，按 2–5 元/kg 估）"
    base["quantity_note"] = "地栽先看前茬、积水、板结和污染历史；低洼地先起垄/排水，不要只加肥。"
    return base

USAGE_BY_STAGE = {
    "flower": ("表层覆盖 / 追肥", "不翻土，沿盆边或行间浅施；避开根颈和花器，施后浇透水。"),
    "fruit": ("表层覆盖 / 追肥", "沿盆边或行间浅施，避开果实和根颈；施后浇透水，保持通风。"),
    "seed": ("拌土作基肥", "与盆土/畦土充分混匀，放在根系下方或周围，不直接贴根。"),
    "transplant": ("定植穴底肥", "定植前把堆肥与穴土混匀，盖一层土再放苗，避免根直接接触。"),
    "planning": ("整地/拌土作基肥", "还没种：先把成熟堆肥混入种植层，或配进盆土；生堆肥不直接下地。"),
    "empty": ("熟化后作下一茬基肥", "这批堆肥先完成熟化；下一茬整地时混入 10–20cm 土层，或按盆拌土。"),
}


def usage_for(crop, stage, setup, scale):
    category = crop.category or ""
    title, generic = USAGE_BY_STAGE.get(stage, USAGE_BY_STAGE["transplant"])
    steps = []
    if setup == "pot":
        if stage in ("flower", "fruit"):
            title = "盆面浅覆盖，不翻土"
            steps = [
                "沿盆边撒 100–200g/盆，避开根颈和茎基；",
                "只轻耙表层约 1cm，不挖到根；",
                "浇透水；每 2–4 周一次，观察叶色再决定是否继续。",
            ]
        else:
            title = "拌土作基肥"
            steps = [
                "每盆取 0.5–1L 成熟堆肥，与盆土按约 1:9–1:10 混匀；",
                "装盆时放在根系下方或周围，不直接贴根；",
                "定植/播种后浇透水。",
            ]
    elif setup == "planter":
        if stage in ("flower", "fruit"):
            title = "槽面浅覆盖 / 行间追肥"
            steps = [
                "沿槽边或株间撒 2–4L/槽，避开根颈；",
                "不翻动根系，轻耙表层后浇透水；",
                "每 2–4 周一次，观察长势。",
            ]
        else:
            title = "槽土混施 / 条施"
            steps = [
                "沿槽边开 5–10cm 浅沟，施 2–4L/槽；",
                "与沟土混匀后覆土，不直接贴根；",
                "浇透水，缓苗后再正常管理。",
            ]
    else:  # ground
        if stage in ("flower", "fruit"):
            title = "行间/株间浅覆盖"
            steps = [
                "每㎡ 2–4kg，撒在行间或株间，避开根颈；",
                "不翻根，轻耙表层或直接覆盖；",
                "浇透水；雨季减量，防止积水。",
            ]
        else:
            title = "全园撒施后翻入土"
            steps = [
                "每㎡ 2–4kg，均匀撒施；",
                "翻入 10–20cm 土层，与土混匀；",
                "整平后浇透水，隔 3–5 天再播种/定植。",
            ]

    if category in ("根茎薯芋类",):
        steps.append("根菜类要混匀、避免高氮和未腐熟堆肥直接接触根，减少分叉。")
    elif category in ("叶菜类", "甘蓝及花菜类"):
        steps.append("叶菜可表面追施；生食叶菜采收前清洗，不使用未熟堆肥。")
    elif category in ("茄果类", "瓜类", "豆类"):
        steps.append("果菜基肥与结果期追肥分开；氮别过量，注意钾钙平衡。")
    elif category in ("球根花卉",):
        steps.append("球根类把堆肥混入种植层，不直接接触球体；忌积水。")
    elif category in ("水果类", "木本花卉", "藤本花卉"):
        steps.append("多年生木本沿盆边/树冠外缘施，不堆在主干根颈。")
    elif category in ("茶及饮料作物",):
        steps.append("茶树喜酸，不用石灰/草木灰类碱性材料。")
    elif category in ("兰科花卉", "观叶及多肉"):
        steps.append("兰花/多肉需肥少，薄肥或少量覆盖，宁少勿多。")
    return {"title": title, "steps": steps, "generic": generic}
