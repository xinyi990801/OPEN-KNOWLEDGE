"""Pilot: comparable planting variants for a few crops."""
from __future__ import annotations

VARIANT_DATA = {
    "napa-cabbage": [
        {"key": "napa-balcony-leaf", "name": "阳台叶用盆栽", "scene": "pot", "scene_label": "盆", "months": [9, 10, 11], "days": "60–80", "difficulty": 1, "container": "18–22cm 深盆，每盆 2–3 棵；底孔排水。", "best_for": "只想摘外叶、空间小、第一次种", "steps": ["播种：覆土 0.5–1cm，保持湿润。", "2–3 片真叶间苗，每盆留 2–3 棵。", "每 2–3 周用成熟堆肥浅覆盖，不追化肥。", "摘外叶分批收，留下心叶继续长。"], "compost": "上盆时每盆 0.5–1L 成熟堆肥拌土；生长期盆面覆盖 100g/盆。", "risks": "秋季高温易虫害；盆浅、缺水会包心差。", "source_type": "通用整理", "source_title": "阳台叶用白菜，参考本地实践整理", "source_note": "不是地方标准；先小面积试。"},
        {"key": "napa-north-autumn", "name": "北方秋播结球", "scene": "ground", "scene_label": "地栽", "months": [8, 9], "days": "80–100", "difficulty": 2, "container": "地栽/小院，株距 30–40cm；先确认前茬和根肿病史。", "best_for": "有院子、想收结球大白菜", "steps": ["育苗或直播，苗龄约 20–25 天。", "定植后浇透水，莲座期控水。", "结球期均匀供水，雨季注意排水。", "叶球紧实后砍收，留 2–3 层外叶保护。"], "compost": "整地每㎡ 2–4kg 成熟堆肥，翻入 10–20cm；结球期不追高氮。", "risks": "高温、积水、根肿病；连作风险高。", "source_type": "地方标准", "source_title": "石家庄 · 春季大白菜露地栽培（协议）", "source_note": "协议为春季露地；秋播需按当地气候调整。"},
        {"key": "napa-south-winter", "name": "南方越冬避雨", "scene": "planter", "scene_label": "种植槽", "months": [10, 11, 12], "days": "70–90", "difficulty": 2, "container": "种植槽深 20–30cm，株距 25–30cm；避雨、防虫网。", "best_for": "福建/华南，冬季温和但多雨", "steps": ["避开高温，10 月后直播或移栽。", "槽边撒草木灰少量仅作辅助，不替代堆肥。", "连续阴雨覆盖避雨，注意通风。", "外叶或叶球达到大小后分批收。"], "compost": "槽土拌入 2–4L/槽成熟堆肥；生长期少量补，不积水。", "risks": "软腐、虫害、积水；高温期不要硬种。", "source_type": "通用整理", "source_title": "南方越冬白菜，结合本地经验与通用管理", "source_note": "没有福建本地专项标准，按避雨/防虫试种。"},
    ],
    "tomato": [
        {"key": "tomato-balcony", "name": "阳台盆栽", "scene": "pot", "scene_label": "盆", "months": [3, 4, 5, 9, 10], "days": "90–110", "difficulty": 2, "container": "25–30cm 深、15–20L 盆；一根稳固支架。", "best_for": "阳台、想看着它开花结果", "steps": ["买苗或育苗，定植时埋到子叶下方。", "插支架，单干整枝，及时绑蔓。", "见干见湿，结果期补钾钙。", "分批采收，记录裂果和脐腐。"], "compost": "上盆 1–2L 成熟堆肥拌土；花期/果期盆面覆盖 100–200g，不买高钾化肥。", "risks": "盆小、光照不足、氮过量会徒长落花。", "source_type": "你的实践", "source_title": "按你的阳台盆/槽条件整理", "source_note": "适合先小规模试种。"},
        {"key": "tomato-north-field", "name": "北方露地育苗", "scene": "ground", "scene_label": "地栽", "months": [3, 4], "days": "100–120", "difficulty": 3, "container": "地栽，行距 50–60cm、株距 35–40cm；搭架。", "best_for": "有院子、想地栽产量", "steps": ["温室/阳畦育苗，晚霜后定植。", "定植后控水蹲苗，第一穗果坐住后追肥。", "单干或双干整枝，及时打杈。", "雨季防裂果，分批收。"], "compost": "整地每㎡ 3–4kg 成熟堆肥；结果期沟施少量成熟堆肥，不追重氮。", "risks": "晚霜、脐腐、裂果、连作病害。", "source_type": "地方标准/指南", "source_title": "北方番茄露地栽培常规", "source_note": "具体品种和播期按当地标准核对。"},
        {"key": "tomato-rain-shelter", "name": "南方避雨槽栽", "scene": "planter", "scene_label": "种植槽", "months": [8, 9, 10], "days": "90–110", "difficulty": 2, "container": "种植槽深 25–30cm，株距 35cm；避雨棚/通风。", "best_for": "华南多雨地区，减少裂果和病害", "steps": ["避开高温暴雨，秋季定植。", "槽边排水要好，覆盖防雨。", "单干整枝，及时摘除病叶。", "果实转色后分批收。"], "compost": "槽土拌 2–4L/槽成熟堆肥；结果期少量追，注意钙。", "risks": "青枯、疫病、积水；通风差易灰霉。", "source_type": "通用整理", "source_title": "华南避雨番茄，通用管理整理", "source_note": "没有本地专项标准，先试种。"},
    ],
    "basil": [
        {"key": "basil-balcony", "name": "阳台盆栽", "scene": "pot", "scene_label": "盆", "months": [4, 5, 6, 7, 8, 9], "days": "50–70", "difficulty": 1, "container": "标准盆 18–22cm，每盆 1–3 棵；排水好。", "best_for": "第一次种香草、想吃就摘", "steps": ["撒播/点播，覆薄土，保持湿润。", "4–6 片叶摘心，促分枝。", "盆面干后浇水，不积水。", "从顶端采叶，留着侧芽继续长。"], "compost": "上盆 0.5L 成熟堆肥；每次采后少量覆盖，不追浓肥。", "risks": "积水烂根、低温停长；开花后叶片变老。", "source_type": "你的实践", "source_title": "按你的阳台条件整理", "source_note": "适合作为香草入门。"},
        {"key": "basil-cut", "name": "多次采叶/打顶", "scene": "pot", "scene_label": "盆", "months": [4, 5, 6, 7, 8], "days": "60–90", "difficulty": 1, "container": "20–25cm 盆，每盆 1–2 棵；留足分枝空间。", "best_for": "想连续采叶、做青酱", "steps": ["苗高 10–15cm 摘顶。", "每次留 2–3 对叶，剪上部嫩梢。", "采后薄施成熟堆肥浸出液。", "见花苞就摘，延长采叶期。"], "compost": "每 3–4 周盆面覆盖 50–100g 成熟堆肥；不施高氮化肥。", "risks": "过度采摘、积水、红蜘蛛。", "source_type": "通用整理", "source_title": "香草打顶与连续采收经验", "source_note": "按品种和长势调整。"},
        {"key": "basil-winter-south", "name": "南方越冬/避雨", "scene": "planter", "scene_label": "种植槽", "months": [10, 11, 12], "days": "60–80", "difficulty": 2, "container": "种植槽/大盆，避雨；寒潮时移入室内。", "best_for": "华南冬季温和地区", "steps": ["秋季播种或扦插。", "寒潮前覆盖/移入室内。", "保持通风，减少浇水。", "摘心采叶，不让它开花。"], "compost": "槽土拌 1–2L/槽成熟堆肥；低温期不追肥。", "risks": "低温落叶、根腐；光照不足徒长。", "source_type": "通用整理", "source_title": "南方香草越冬经验", "source_note": "没有本地标准，按天气保护。"},
    ],
}


def for_crop(crop_key):
    return VARIANT_DATA.get(crop_key, [])


def find(crop_key, variant_key):
    return next((item for item in for_crop(crop_key) if item["key"] == variant_key), None)
