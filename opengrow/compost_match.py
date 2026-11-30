"""以材料反推堆肥方式：先问家里有什么，再推荐方法。"""
from __future__ import annotations

from .compost_guides import METHODS

MATERIAL_GROUPS = [
    ("碳料", "干、褐、粗；提供碳和透气", [
        ("dry_leaves", "干叶/枯枝"), ("cardboard", "纸板/无涂层纸"), ("wood_chips", "木屑"),
        ("straw", "稻草/秸秆"), ("sawdust", "锯末"), ("paper", "废纸/报纸"),
    ]),
    ("氮料", "湿、绿、鲜；提供氮和水分", [
        ("kitchen", "果蔬厨余"), ("coffee", "咖啡渣"), ("tea", "茶渣"),
        ("grass", "鲜草/草屑"), ("eggshell", "蛋壳"), ("manure", "畜禽粪"),
    ]),
    ("设备/辅料", "决定能做哪种方式", [
        ("bin_air", "有氧堆肥箱/桶"), ("bin_sealed", "密封桶/袋"), ("worm_bin", "蚯蚓箱"),
        ("worms", "蚯蚓"), ("bran", "发酵麸/EM菌"), ("sugar", "红糖/糖蜜"),
        ("rice_water", "淘米水"), ("air_pump", "气泵/曝气"), ("mature", "成熟堆肥"),
    ]),
    ("不建议直接做", "会臭、招虫或难腐熟", [
        ("meat", "肉类/油脂/乳制品"), ("pet_waste", "猫狗粪便"),
    ]),
]

MATERIAL_LABELS = {key: label for _, _, rows in MATERIAL_GROUPS for key, label in rows}
MATERIAL_KIND = {}
for group, _, rows in MATERIAL_GROUPS:
    for key, _label in rows:
        MATERIAL_KIND[key] = {"碳料": "carbon", "氮料": "nitrogen", "设备/辅料": "equipment", "不建议直接做": "avoid"}[group]

SPACE_LABELS = {"balcony": "阳台/窗台", "small_yard": "小院/露台", "yard": "院子/农地"}
TIME_LABELS = {"2weeks": "2 周内", "1month": "约 1 个月", "2months": "2 个月以上", "ongoing": "长期养着"}
SMELL_LABELS = {"low": "不能有气味", "some": "少量气味可接受", "okay": "通风好，气味可接受"}


def match(materials, space="balcony", time="1month", smell="low"):
    selected = set(materials)
    carbon = [k for k in selected if MATERIAL_KIND.get(k) == "carbon"]
    nitrogen = [k for k in selected if MATERIAL_KIND.get(k) == "nitrogen"]
    equipment = [k for k in selected if MATERIAL_KIND.get(k) == "equipment"]
    avoid = [k for k in selected if MATERIAL_KIND.get(k) == "avoid"]
    reasons = []
    warnings = []
    if avoid:
        warnings.append("肉类/油脂/乳制品/猫狗粪便不建议放进家庭堆肥：易臭、招虫、病原风险。")
    if not carbon:
        warnings.append("还没有碳料。先攒干叶、纸板、木屑或稻草；只有厨余容易湿臭。")
    if not nitrogen and not selected.intersection({"kitchen", "coffee", "tea", "grass"}):
        warnings.append("还没有氮料。没有厨余/鲜草，堆肥会启动很慢。")
    if not selected:
        return {"best": None, "options": [], "reasons": [], "warnings": ["先选至少一种材料，或直接买成熟堆肥。"],
                "carbon": carbon, "nitrogen": nitrogen, "equipment": equipment, "avoid": avoid,
                "mode": "buy"}

    scores = {}
    notes = {k: [] for k in METHODS}
    def add(method, points, reason):
        scores[method] = scores.get(method, 0) + points
        notes[method].append(reason)

    if carbon:
        for method in ("box", "berkeley", "worm", "worm-tower"):
            add(method, 3, "有碳料，可做固体堆肥")
    if nitrogen:
        for method in ("box", "berkeley", "worm", "worm-tower", "bokashi", "enzymes"):
            add(method, 2, "有氮料，可提供水分和氮")
    if selected.intersection({"dry_leaves", "straw", "wood_chips", "sawdust", "cardboard"}):
        add("box", 2, "干叶/秸秆/木屑适合做通气堆肥")
        add("berkeley", 2, "有足够干料，适合热堆肥")
    if "kitchen" in selected:
        for method in ("worm", "worm-tower", "worm-bathtub", "bokashi", "enzymes"):
            add(method, 2, "厨余适合蚯蚓箱/波卡西/酵素")
    if "bin_air" in selected:
        add("box", 4, "已有有氧箱/桶")
    if "bin_sealed" in selected:
        add("bokashi", 3, "有密封桶，可做波卡西")
        add("enzymes", 2, "有密封容器，可做酵素")
    if "worm_bin" in selected or "worms" in selected:
        add("worm", 4, "已有蚯蚓箱/蚯蚓")
    if "bran" in selected:
        add("bokashi", 4, "有发酵麸/EM 菌")
    if "sugar" in selected:
        add("enzymes", 4, "有红糖/糖蜜")
    if "rice_water" in selected:
        add("enzymes", 2, "有淘米水可一起发酵")
    if "air_pump" in selected and "mature" in selected:
        add("compost-tea", 5, "有气泵和成熟堆肥，可做堆肥茶")
    if "mature" in selected and "air_pump" not in selected:
        add("compost-tea", 1, "有成熟堆肥，但没有气泵，堆肥茶效果有限")
    if space == "balcony":
        add("box", 1, "阳台可用带盖有氧箱")
        add("worm", 2, "阳台小空间适合蚯蚓箱")
        add("bokashi", 2, "没有院子时密封发酵更合适")
        warnings.append("阳台优先选带盖、低气味方案；不要开放式堆肥。") if smell == "low" else None
    if space == "small_yard":
        add("box", 2, "小院/露台可放有氧箱")
        add("worm-tower", 1, "小院可试蚯蚓塔")
    if space == "yard":
        add("berkeley", 4, "有院子/农地，可做伯克利热堆肥")
        add("box", 2, "院子可放大容量通气箱")
        add("worm-bathtub", 2, "院子可放浴缸蚯蚓床")
    if time == "2weeks":
        add("bokashi", 2, "波卡西发酵约 2 周，但不是最终腐熟")
        add("enzymes", 2, "酵素约 1–3 个月，不能当堆肥")
        add("berkeley", 1, "伯克利约 2–3 周，但需要频繁翻堆")
    if time == "1month":
        add("box", 1, "通气箱通常约 4–8 周")
        add("bokashi", 1, "波卡西约 2–4 周，之后还要处理")
    if time == "2months":
        add("box", 2, "有足够时间做完整堆肥")
        add("berkeley", 1, "可做热堆肥并完成腐熟")
    if smell == "low":
        add("worm", 2, "蚯蚓箱气味低")
        add("bokashi", 1, "密封发酵气味较低")
        add("compost-tea", 0, "堆肥茶需及时用完，气味另计")
    if smell == "okay":
        add("berkeley", 2, "通风好可接受热堆肥气味")
        add("box", 1, "通气箱气味可控")

    # 关键否定规则
    if "box" in scores and (not carbon or not nitrogen):
        scores["box"] -= 3
        notes["box"].append("缺碳或氮，先攒料再开箱")
    if "berkeley" in scores and (space != "yard" or not carbon or not nitrogen):
        scores["berkeley"] -= 3
        notes["berkeley"].append("伯克利需要院子/农地、较大体量和足量碳氮料")
    if "worm" in scores and "kitchen" not in selected:
        scores["worm"] -= 2
        notes["worm"].append("蚯蚓箱主要处理厨余，没有厨余时优先级降低")
    if "bokashi" in scores and "bin_sealed" not in selected and "bran" not in selected:
        scores["bokashi"] -= 2
        notes["bokashi"].append("波卡西需要密封桶和发酵麸")
    if "enzymes" in scores and "sugar" not in selected:
        scores["enzymes"] -= 2
        notes["enzymes"].append("酵素需要红糖/糖蜜")
    if "compost-tea" in scores and "air_pump" not in selected:
        scores["compost-tea"] -= 2
        notes["compost-tea"].append("没有气泵，堆肥茶容易缺氧")
    scores["biofertilizer"] = scores.get("biofertilizer", 0) - 6
    notes["biofertilizer"].append("厌氧液体生物肥是课程资料，涉及新鲜粪肥，不建议作为第一选择")

    ordered = sorted(scores.items(), key=lambda pair: (-pair[1], pair[0]))
    options = []
    for key, score in ordered[:4]:
        if key not in METHODS or score <= 0:
            continue
        method = METHODS[key]
        options.append({
            "key": key, "title": method["title"], "score": score,
            "time": method.get("time", ""), "space": method.get("space", ""),
            "smell": method.get("smell", ""), "cost": method.get("cost", ""),
            "reasons": list(dict.fromkeys(notes[key]))[:4],
            "warnings": [],
        })
    if not options:
        warnings.append("现有材料不足以做可靠的家庭堆肥，建议先买成熟堆肥，或先攒干料。")
        return {"best": None, "options": [], "reasons": reasons, "warnings": warnings,
                "carbon": carbon, "nitrogen": nitrogen, "equipment": equipment, "avoid": avoid,
                "mode": "buy"}
    from .compost_recipe import for_method as _recipe
    recipe = _recipe(options[0]["key"], "pot", "3")
    options[0]["ratio"] = recipe["ratio"]
    options[0]["batch"] = recipe["batch"]
    best = options[0]
    if best["key"] == "enzymes":
        best_warning = "酵素是液体发酵，不是堆肥；不能替代成熟堆肥。"
    elif best["key"] == "bokashi":
        best_warning = "波卡西是预处理，不是最终腐熟；之后还要进土或堆肥。"
    elif best["key"] == "biofertilizer":
        best_warning = "厌氧液体生物肥是课程资料，涉及新鲜粪肥，不建议作为第一选择。"
    else:
        best_warning = ""
    return {"best": best, "options": options, "reasons": reasons, "warnings": warnings,
            "carbon": carbon, "nitrogen": nitrogen, "equipment": equipment, "avoid": avoid,
            "mode": "make", "best_warning": best_warning}


METHOD_REQUIREMENTS = {
    "box": [("carbon", "碳料"), ("nitrogen", "氮料"), ("bin_air", "有氧箱/带孔桶")],
    "berkeley": [("carbon", "碳料"), ("nitrogen", "氮料"), ("__yard", "院子/农地 1.5×1.5m")],
    "worm": [("kitchen", "厨余"), ("worm_bin", "蚯蚓箱或蚯蚓"), ("__bedding", "纸板/干叶垫料")],
    "worm-tower": [("kitchen", "厨余"), ("__outdoor", "院子/小院"), ("worms", "蚯蚓")],
    "worm-bathtub": [("kitchen", "厨余"), ("__yard", "院子/农地"), ("worms", "蚯蚓")],
    "bokashi": [("kitchen", "厨余"), ("bin_sealed", "密封桶/袋"), ("bran", "发酵麸/EM菌")],
    "enzymes": [("kitchen", "厨余"), ("sugar", "红糖/糖蜜"), ("bin_sealed", "密封瓶/桶")],
    "compost-tea": [("mature", "成熟堆肥"), ("air_pump", "气泵/曝气"), ("__water", "水桶")],
    "biofertilizer": [("__course", "课程资料/新鲜粪肥"), ("bin_sealed", "密封容器")],
}


def method_choices(materials, setup="pot", best_key=""):
    """All method alternatives, each with what the user is missing."""
    from .compost_recipe import for_method
    selected = set(materials)
    space = {"pot": "balcony", "planter": "small_yard", "ground": "yard"}.get(setup, "balcony")
    choices = []
    for key, method in METHODS.items():
        if key == "biofertilizer":
            # Keep it visible only if explicitly considered; it is a course material, not a first choice.
            pass
        missing = []
        for need, label in METHOD_REQUIREMENTS.get(key, []):
            if need == "__yard" and space != "yard":
                missing.append(label)
            elif need == "__outdoor" and space not in ("small_yard", "yard"):
                missing.append(label)
            elif need == "__bedding" and not selected.intersection({"paper", "cardboard", "dry_leaves"}):
                missing.append(label)
            elif need == "__water":
                # A water bucket is assumed to be available; not a blocker.
                continue
            elif need == "__course":
                missing.append(label)
            elif not need.startswith("__") and need not in selected:
                missing.append(label)
        recipe = for_method(key, setup, "3")
        choices.append({"key": key, "title": method["title"], "time": method.get("time", ""),
                        "cost": method.get("cost", ""), "missing": missing,
                        "ratio": recipe["ratio"], "batch": recipe["batch"],
                        "available": not missing, "recommended": key == best_key,
                        "warning": "课程资料；涉及新鲜粪肥，不建议作为第一选择。" if key == "biofertilizer" else ""})
    choices.sort(key=lambda c: (0 if c["recommended"] else 1, 0 if c["available"] else 1, c["title"]))
    return choices
