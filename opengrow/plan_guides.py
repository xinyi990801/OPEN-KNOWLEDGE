# -*- coding: utf-8 -*-
"""全作物方案生成器的品类指南：通用步骤 + 重点作物覆盖。"""

CATEGORY_GROUP = {
    "叶菜类": "leafy", "甘蓝及花菜类": "leafy",
    "根茎薯芋类": "root",
    "茄果类": "fruiting", "瓜类": "fruiting",
    "豆类": "legume",
    "水果类": "fruit", "坚果作物": "fruit",
    "草本花卉": "flower", "木本花卉": "flower", "藤本花卉": "flower", "观赏植物": "flower",
    "球根花卉": "bulb", "兰科花卉": "orchid", "观叶及多肉": "succulent",
    "葱蒜及香辛类": "allium",
    "粮食作物": "field", "油料作物": "field", "纤维及糖料": "field", "牧草及绿肥": "field",
    "茶及饮料作物": "tea", "观赏水生植物": "water",
}

POT_OPTIONS = [
    ("small", "小盆 12–15cm", "窗台/香草/少量叶菜"),
    ("standard", "标准盆 18–22cm", "叶菜/草花/草莓"),
    ("deep", "深盆 25cm 以上", "果菜/球根/果树"),
]

BASE = {
    "leafy": {
        "pot": "standard", "soil": "疏松、保水排水兼顾，pH 6–6.8；成熟堆肥作底肥，追肥少量多次。",
        "methods": [("direct", "直接播种", "撒播/点播，覆薄土，保持湿润；出苗后间苗。"), ("transplant", "育苗移栽", "2–3 片真叶带土移栽，别埋心叶。")],
        "recommend": "direct", "days": 45, "planting": "播种或移栽", "care": "保持土壤湿润；高温遮阴，追肥少量多次。",
        "why": "叶菜根浅、生长期短，适合浅盆和稳定水分；氮肥过多易徒长、品质下降。",
        "fail": "盆太浅、缺水或高温会抽薹、叶片发苦。",
    },
    "root": {
        "pot": "deep", "soil": "疏松、无石块、排水好；pH 6–6.8，忌新鲜高氮粪肥。",
        "methods": [("direct", "直接播种", "条播/点播，及时间苗，根膨大期均匀供水。")],
        "recommend": "direct", "days": 70, "planting": "直播", "care": "间苗、均匀供水；根膨大期忌忽干忽湿。",
        "why": "根菜需要深而松的土层；氮过多只长叶不长根。",
        "fail": "土硬、石块多或氮过量会导致分叉、根小。",
    },
    "fruiting": {
        "pot": "deep", "soil": "疏松肥沃、排水好，pH 6–6.8；成熟堆肥作底肥，结果期补钾钙。",
        "methods": [("transplant", "育苗移栽", "真叶展开后带土定植，浇透定根水。"), ("seedling", "买苗定植", "保护根坨，尽快定植。")],
        "recommend": "transplant", "days": 90, "planting": "育苗移栽/买苗定植", "care": "搭架、整枝、见干见湿；结果期补钾钙，防裂果。",
        "why": "果菜根系深、需光多，结果期养分需求高；氮过多会徒长、坐果差。",
        "fail": "盆浅、光照不足或氮过量，会落花、徒长、果小。",
    },
    "legume": {
        "pot": "standard", "soil": "疏松、排水好，pH 6–7；苗期少氮，磷钾和根瘤菌更重要。",
        "methods": [("direct", "直接播种", "按标签播深，出苗后搭架/引蔓。")],
        "recommend": "direct", "days": 75, "planting": "直播", "care": "苗期控水控氮，开花结荚期均匀供水。",
        "why": "豆科能固氮，苗期氮多会只长叶；根瘤需要透气土壤。",
        "fail": "积水烂根、氮过量或高温会落花。",
    },
    "fruit": {
        "pot": "deep", "soil": "疏松、排水好、富含有机质；多年生果树注意 pH 与盆土体积。",
        "methods": [("seedling", "买苗定植", "保护根坨，浅栽，浇透定根水。")],
        "recommend": "seedling", "days": 120, "planting": "买苗定植", "care": "光照充足，见干见湿；花期控水，果期补钾。",
        "why": "果树需要大盆和稳定根系；盆栽限制产量，重点在养根和光照。",
        "fail": "盆小、积水或光照不足会落果、黄叶。",
    },
    "flower": {
        "pot": "standard", "soil": "疏松、排水好、富含有机质，pH 6–7；薄肥勤施。",
        "methods": [("transplant", "育苗移栽", "真叶展开后带土定植。"), ("seedling", "买苗定植", "保护根坨，尽快定植。")],
        "recommend": "transplant", "days": 70, "planting": "育苗移栽/买苗", "care": "光照充足、通风；氮过多会徒长、延迟开花。",
        "why": "花卉需光和高钾；氮过多会只长叶不开花。",
        "fail": "光照不足、氮过量或积水会徒长、烂根、不开花。",
    },
    "bulb": {
        "pot": "deep", "soil": "疏松排水的沙质土，pH 6–7；忌积水，球根自身有养分。",
        "methods": [("bulb", "种球", "球尖朝上，覆土到球顶以上，浇透水。")],
        "recommend": "bulb", "days": 90, "planting": "种球", "care": "冷凉发根，出芽后给光；花后养球，忌积水。",
        "why": "球根怕积水，需要低温和排水；过量氮会烂球。",
        "fail": "积水、暖气房高温或未腐熟肥料会烂球、消苞。",
    },
    "orchid": {
        "pot": "small", "soil": "透气兰花基质（树皮/水苔），不是普通园土；薄肥勤施。",
        "methods": [("seedling", "买苗定植", "保护根系，基质透气，散射光。")],
        "recommend": "seedling", "days": 120, "planting": "买苗上盆", "care": "明亮散射光、通风；见干见湿，忌积水。",
        "why": "兰花根系需要透气，普通土会烂根；需肥量低。",
        "fail": "积水、暴晒或浓肥会烂根、黄叶。",
    },
    "succulent": {
        "pot": "small", "soil": "颗粒多、排水快；少量缓释肥或薄肥。",
        "methods": [("seedling", "买苗定植", "修根晾干后上盆，先别浇水。")],
        "recommend": "seedling", "days": 60, "planting": "买苗上盆", "care": "充足光照、控水；宁干勿湿。",
        "why": "多肉/观叶耐旱，浓肥和积水比缺肥更危险。",
        "fail": "浇水过多、浓肥会烂根；光照不足会徒长。",
    },
    "allium": {
        "pot": "standard", "soil": "疏松、排水好，pH 6–7；氮适量，注意硫和排水。",
        "methods": [("direct", "直播/种蒜", "按行距播种或栽蒜，覆土。")],
        "recommend": "direct", "days": 60, "planting": "直播/种蒜", "care": "保持湿润但不积水；割收后追肥。",
        "why": "葱蒜类根系浅，需硫和排水；氮过多叶软。",
        "fail": "积水烂根，氮过量叶软、味淡。",
    },
    "field": {
        "pot": "deep", "soil": "普通大田/大盆；按测土配方施肥，盆栽只作观察。",
        "methods": [("direct", "播种", "按作物播期和密度播种。")],
        "recommend": "direct", "days": 100, "planting": "播种", "care": "按当地农时和测土结果管理水肥。",
        "why": "大田作物需光量大、根系深，盆栽只能小规模观察。",
        "fail": "盆小、密度大或光照不足会严重减产。",
    },
    "tea": {
        "pot": "deep", "soil": "酸性土 pH 4.5–6.0，排水好；钙镁材料慎用。",
        "methods": [("seedling", "买苗定植", "酸性基质，浅栽，遮阴缓苗。")],
        "recommend": "seedling", "days": 120, "planting": "买苗定植", "care": "散射光/遮阴，保持酸性，薄肥。",
        "why": "茶树喜酸；普通土和石灰会黄叶。",
        "fail": "pH 偏高、积水会黄叶、烂根。",
    },
    "water": {
        "pot": "standard", "soil": "水生基质/塘泥，保持浅水；注意藻类。",
        "methods": [("seedling", "买苗/分株", "栽入基质，逐步加水。")],
        "recommend": "seedling", "days": 90, "planting": "分株/买苗", "care": "浅水、充足光照；少量多次补肥。",
        "why": "水生植物需稳定水位和光照；养分过多会爆藻。",
        "fail": "水质恶化、缺光会黄叶、烂根。",
    },
}

OVERRIDES = {
    "chickpea": {
        "pot": "deep", "potText": "25cm 以上深盆/种植槽，每盆 1–2 株；根系较深，底部排水要好。",
        "soil": "疏松、排水好，pH 6–7.5；少氮，磷钾和根瘤菌更重要；忌黏重积水土。",
        "methods": [("direct", "直接播种", "穴播 2–3 粒，覆土 3–5cm，株距 15–20cm；矮生/半矮生一般不需要搭架，出苗后间苗。")],
        "recommend": "direct", "days": "90–110", "planting": "直播",
        "care": "苗期控水控氮，开花结荚期均匀供水；雨季避雨、防积水；通风要好。",
        "why": "豆科能固氮，苗期氮多会只长叶；根瘤需要透气土壤。鹰嘴豆喜凉爽干燥，福建高温多雨时建议先小面积试种/避雨。",
        "fail": "积水烂根、氮过量、高温高湿会落花、根腐；连作病害风险高。",
    },
    "strawberry": {
        "pot": "standard", "potText": "18–22cm 深盆，每盆 1–2 株；排水要好。",
        "soil": "疏松、排水好、pH 5.5–6.5；成熟堆肥少量作底肥。",
        "methods": [("seedling", "买苗定植", "根颈与土面平，弓背朝外，浇透定根水。"), ("transplant", "育苗移栽", "3–4 片真叶带土移栽，不埋心。")],
        "recommend": "seedling", "days": 70, "planting": "买苗定植", "care": "光照充足；花期控水、通风，果期垫果防霉。",
        "why": "草莓根浅怕积水，低温弱光易休眠；钙与水分稳定有关。",
        "fail": "埋心会烂，积水会烂根，低温高湿易灰霉。",
    },
    "tomato": {
        "pot": "deep", "potText": "25–30cm 深、15–20L 盆；底部排水孔。",
        "soil": "疏松肥沃、pH 6–6.8；园土+成熟堆肥+珍珠岩。",
        "methods": [("transplant", "育苗移栽", "埋到子叶下方，浇透定根水，插支架。")],
        "recommend": "transplant", "days": 90, "planting": "育苗移栽", "care": "充足光照，搭架整枝；结果期补钾钙，见干见湿。",
        "why": "番茄根系深、需光多，结果期需钾钙；氮过多徒长。",
        "fail": "盆浅、光照不足或氮过量会落花、徒长、脐腐。",
    },
    "lettuce": {
        "pot": "standard", "potText": "15–20cm 深盆；每株留 15–20cm 间距。",
        "soil": "疏松、保水排水兼顾，pH 6–6.8；成熟堆肥作底肥。",
        "methods": [("direct", "直接播种", "撒播/点播，覆薄土，保持湿润，出苗后间苗。"), ("transplant", "育苗移栽", "2–3 片真叶带土移栽，别埋心叶。")],
        "recommend": "direct", "days": 45, "planting": "直播/育苗移栽", "care": "保持湿润，高温遮阴；追肥少量多次。",
        "why": "生菜根浅、生长期短，适合浅盆；高温易抽薹。",
        "fail": "缺水、高温或氮过量会抽薹、叶苦。",
    },
    "tulip": {
        "pot": "deep", "potText": "盆深 20cm 以上，20cm 盆可种 5–8 球；排水好。",
        "soil": "疏松排水的沙质土，pH 6–7；忌积水。",
        "methods": [("bulb", "种球", "球尖朝上，覆土距球顶 5–10cm，浇透水，冷凉发根。")],
        "recommend": "bulb", "days": 90, "planting": "种球", "care": "冷凉发根；出芽后给光；花后养球，忌积水。",
        "why": "郁金香球根需要低温和排水；暖气房高温会打乱春化。",
        "fail": "积水、高温或未腐熟肥料会烂球、消苞。",
    },
    "blueberry": {
        "pot": "deep", "potText": "25–30L 盆，底部排水好。",
        "soil": "酸性土 pH 4.5–5.5（泥炭/松针土）；普通堆肥少量，避免石灰。",
        "methods": [("seedling", "买苗定植", "浅栽，根颈与土面平，浇透水。")],
        "recommend": "seedling", "days": 120, "planting": "买苗定植", "care": "充足光照，保持酸性、湿润但不积水。",
        "why": "蓝莓喜酸；普通土/石灰会黄叶。",
        "fail": "pH 偏高、积水会黄叶、烂根。",
    },
}


def guide_for(crop):
    group = CATEGORY_GROUP.get(crop.category, "flower")
    base = dict(BASE[group])
    base.update({"group": group, "name": crop.name, "category": crop.category})
    override = OVERRIDES.get(crop.pk)
    if override:
        base.update(override)
    base.setdefault("potText", dict((key, label) for key, label, _ in POT_OPTIONS)[base["pot"]])
    return base


def tasks_for(guide):
    name = guide["name"]
    return [
        {"offset": 0, "title": guide["planting"], "detail": guide["care"]},
        {"offset": 7, "title": "缓苗/出苗检查", "detail": "看叶片、盆土和温度；不追肥，保持见干见湿。"},
        {"offset": 21, "title": "追肥/松土", "detail": "成熟堆肥少量覆盖或稀释液；松土、除草，观察长势。"},
        {"offset": 35, "title": "中期检查", "detail": "看叶背虫害、叶色和水分；一次只调整一个变量。"},
        {"offset": 49, "title": "关键期管理", "detail": guide["care"]},
        {"offset": guide["days"], "title": "采收/复盘", "detail": "记录产量、口感、失败点，决定下一茬。"},
    ]


def tasks_for_stage(guide, stage):
    """不同阶段给不同任务：还没种、开花、结果、空茬不能都从定植开始。"""
    name = guide["name"]
    care = guide.get("care", "")
    if stage == "planning":
        return [
            {"offset": 0, "title": "开始做堆肥 / 备土", "detail": "按推荐批量备料：碳料 + 氮料，湿度像拧过的海绵；同时确认盆/槽/地块排水。"},
            {"offset": 7, "title": "检查堆肥", "detail": "看温度、湿度和气味；太干补水，太湿加干料并翻松。"},
            {"offset": 21, "title": "翻堆 / 检查熟化", "detail": "翻堆后记录是否再升温；未熟继续熟化，不急着用。"},
            {"offset": 42, "title": "整地 / 拌土", "detail": "成熟堆肥混入种植层或盆土，按推荐用量；不直接贴根。"},
            {"offset": 56, "title": "准备种苗", "detail": "按参考窗口准备种子/苗；确认天气、光照和容器。"},
            {"offset": 70, "title": "计划播种 / 定植", "detail": "如果堆肥没赶趟，先用成熟成品；本批留给下一茬。"},
        ]
    if stage == "flower":
        return [
            {"offset": 0, "title": "开花期管理", "detail": care},
            {"offset": 7, "title": "授粉 / 通风", "detail": "阳台无风时轻摇花序或毛笔授粉；通风降湿，避免花器长期潮湿。"},
            {"offset": 14, "title": "薄肥 / 控水", "detail": "成熟堆肥浅覆盖或稀释液，少量；控水、防裂果。"},
            {"offset": 28, "title": "病虫害检查", "detail": "看花器、叶背和盆土；发现灰霉/虫害先隔离处理。"},
            {"offset": 42, "title": "采收 / 记录", "detail": "分批采收，记录产量、口感和问题。"},
        ]
    if stage == "fruit":
        return [
            {"offset": 0, "title": "结果/采收期管理", "detail": care},
            {"offset": 7, "title": "分批采收", "detail": "成熟即采，避免过熟；采后遮阴/降温。"},
            {"offset": 14, "title": "追肥 / 防霉", "detail": "成熟堆肥少量或稀释液；通风、垫果、摘病果。"},
            {"offset": 28, "title": "记录复盘", "detail": "记录产量、口感、病害和失败点，决定下一茬。"},
        ]
    if stage == "empty":
        return [
            {"offset": 0, "title": "清理残体", "detail": "清除病叶/病果和旧根，工具消毒；不要混入健康堆肥。"},
            {"offset": 7, "title": "做堆肥 / 改土", "detail": "按推荐方法处理残体和厨余；同时补成熟堆肥、翻松土壤。"},
            {"offset": 30, "title": "检查熟化", "detail": "翻堆、看温度/湿度；未熟不能用于下一茬食用作物。"},
            {"offset": 60, "title": "下一茬准备", "detail": "换科轮作、确认排水；不要连续种同一种。"},
        ]
    return tasks_for(guide)
