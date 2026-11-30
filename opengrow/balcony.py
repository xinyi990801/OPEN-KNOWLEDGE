import json

from django import forms
from django.conf import settings
from django.shortcuts import render
from django.utils import timezone

from .models import BalconyCrop, Crop

CITY_CLIMATE = json.loads((settings.BASE_DIR / "data" / "city-climate.json").read_text(encoding="utf-8"))
CROP_CLIMATE = json.loads((settings.BASE_DIR / "data" / "balcony-climate.json").read_text(encoding="utf-8"))
# 秦岭—淮河以北集中供暖的省级行政区；仅用于冬季封闭阳台的估算，不代替真实现场。
HEATING_PROVINCES = {
    "北京市", "天津市", "河北省", "山西省", "内蒙古自治区", "辽宁省", "吉林省", "黑龙江省",
    "山东省", "河南省", "陕西省", "甘肃省", "青海省", "宁夏回族自治区", "新疆维吾尔自治区", "西藏自治区",
}

# Relative positions for a city selector, not geographic coordinates or boundaries.
CITIES = (
    ("湖州", 2, 1), ("嘉兴", 3, 1), ("杭州", 2, 2), ("绍兴", 3, 2),
    ("宁波", 4, 2), ("舟山", 5, 2), ("衢州", 1, 3), ("金华", 2, 3),
    ("台州", 4, 3), ("丽水", 2, 4), ("温州", 3, 4),
)
# 全国主要城市（按省分组）。省名必须与 data/balcony-crops.json 的 windows 键一致。
# 每个省级行政区至少有一个可选城市；浙江保留全部 11 市供示意地图点击。
# Django ChoiceField 的分组格式是 (组名, [(值, 显示名), ...])。
def _cities(province, names):
    return (province, [(name, name) for name in names])


NATIONAL_CITIES = (
    _cities("北京市", ["北京"]),
    _cities("天津市", ["天津"]),
    _cities("河北省", ["石家庄", "保定"]),
    _cities("山西省", ["太原"]),
    _cities("内蒙古自治区", ["呼和浩特", "包头"]),
    _cities("辽宁省", ["沈阳", "大连"]),
    _cities("吉林省", ["长春"]),
    _cities("黑龙江省", ["哈尔滨"]),
    _cities("上海市", ["上海"]),
    _cities("江苏省", ["南京", "苏州"]),
    _cities("浙江省", [name for name, _, _ in CITIES]),
    _cities("安徽省", ["合肥"]),
    _cities("福建省", ["福州", "厦门"]),
    _cities("江西省", ["南昌"]),
    _cities("山东省", ["济南", "青岛"]),
    _cities("河南省", ["郑州"]),
    _cities("湖北省", ["武汉"]),
    _cities("湖南省", ["长沙"]),
    _cities("广东省", ["广州", "深圳"]),
    _cities("广西壮族自治区", ["南宁"]),
    _cities("海南省", ["海口", "三亚"]),
    _cities("重庆市", ["重庆"]),
    _cities("四川省", ["成都"]),
    _cities("贵州省", ["贵阳"]),
    _cities("云南省", ["昆明"]),
    _cities("西藏自治区", ["拉萨"]),
    _cities("陕西省", ["西安"]),
    _cities("甘肃省", ["兰州"]),
    _cities("青海省", ["西宁"]),
    _cities("宁夏回族自治区", ["银川"]),
    _cities("新疆维吾尔自治区", ["乌鲁木齐"]),
    _cities("香港特别行政区", ["香港"]),
    _cities("澳门特别行政区", ["澳门"]),
    _cities("台湾省", ["台北"]),
)
CITY_PROVINCE = {city: province for province, cities in NATIONAL_CITIES for city, _ in cities}

# 浙江示例 SVG 的城市点位。由相对栅格坐标映射到 viewBox，非经纬度、非行政边界。
CITY_POINTS = tuple((name, 60 + (x - 1) * 95, 55 + (y - 1) * 85) for name, x, y in CITIES)
RECOMMENDATION_MODES = {"easy": "容易种成的", "experience": "体验感强的"}
GOALS = [("beauty", "好看"), ("taste", "好吃"), ("fun", "好玩")]


def city_climate(city, month):
    row = CITY_CLIMATE.get(city)
    if not row:
        return None
    normal = next((item for item in row["normals"] if item["month"] == month), None)
    if not normal:
        return None
    return {"temp": normal["temp_mean"], "precip": normal["precip_mean"],
            "source": row.get("source", ""), "lat": row.get("lat"), "lon": row.get("lon")}


def city_winter_zone(city):
    row = CITY_CLIMATE.get(city)
    if not row:
        return "temperate"
    jan = next((item["temp_mean"] for item in row["normals"] if item["month"] == 1), None)
    if jan is None:
        return "temperate"
    if jan >= 15:
        return "tropical"
    if jan >= 5:
        return "subtropical"
    if jan >= -5:
        return "temperate"
    return "cold"


def balcony_index(province=None):
    """从数据库读取阳台作物元数据，返回 [{key, name, traits, sun_min, support, reason, windows}]。

    每个作物带一份适用该省的季节窗口（优先省份覆盖，其次 default）。
    """
    rows = []
    for balcony in BalconyCrop.objects.filter(active=True).select_related("crop").prefetch_related("windows"):
        window_map = {w.region: w for w in balcony.windows.all()}
        windows = {region: w.months for region, w in window_map.items()}
        selected = window_map.get(province) if province else None
        months = selected.months if selected else windows.get("default", [])
        rows.append({
            "key": balcony.crop.key,
            "name": balcony.crop.name,
            "traits": balcony.traits,
            "sun_min": balcony.sun_hours_min,
            "needs_support": balcony.needs_support,
            "reason": balcony.reason,
            "recommendation": balcony.recommendation,
            "months": months,
            "has_region_window": bool(selected),
            "source": selected.source if selected else "default",
            "source_note": selected.source_note if selected else "",
            "source_url": selected.source_url if selected else "",
        })
    return rows


COMMON_VEGETABLES = {
    "tomato", "cherry-tomato", "chili-pepper", "cucumber", "lettuce", "bok-choy", "napa-cabbage",
    "eggplant", "daikon", "carrot", "spinach", "potato", "sweet-potato", "strawberry",
    "luffa", "pumpkin", "wax-gourd", "zucchini", "bitter-melon", "celery", "garlic-chives",
    "scallion", "cilantro", "kale", "crown-daisy",
}
COMMON_FLOWERS = {
    "rose", "hydrangea", "jasmine", "kalanchoe", "pelargonium", "petunia", "pansy",
    "chrysanthemum", "tulip", "hyacinth", "narcissus", "azalea", "gardenia", "portulaca",
}


def common_crop_score(key):
    if key in COMMON_VEGETABLES:
        return 2
    if key in COMMON_FLOWERS:
        return 1
    return 0


def rank_crops(city, month, sun, support=False, mode="easy", goals=None):
    """给向导/推荐共用：按城市气候、季节窗口、可食性和偏好排序。"""
    goals = set(goals or [])
    province = CITY_PROVINCE.get(city)
    rows = balcony_index(province)
    climate = city_climate(city, month)
    month_temp = climate["temp"] if climate else None
    winter_zone = city_winter_zone(city)
    heated_city = province in HEATING_PROVINCES and month in (11, 12, 1, 2, 3)
    ranked = []
    for row in rows:
        if sun < row["sun_min"] or (row["needs_support"] and not support):
            continue
        in_season = month in row["months"]
        profile = CROP_CLIMATE.get(row["key"], {})
        recommendation = row["recommendation"].get(mode, {})
        effective_temp = month_temp
        heated_used = False
        cold = heat = frost = False
        zone, zone_rank, region_rank = "temperate", 1, 1
        if month_temp is not None:
            heated_used = bool(heated_city and profile.get("indoor_ok") and month_temp < profile.get("temp_min", 0))
            effective_temp = 18 if heated_used else month_temp
            cold = effective_temp < profile.get("temp_min", -99)
            heat = month_temp > profile.get("temp_max", 99)
            frost = (not heated_used) and month_temp < 5 and bool(profile.get("frost_tender"))
            zone = profile.get("zone", "temperate")
            zone_temp = effective_temp
            if winter_zone in ("tropical", "subtropical"):
                region_rank = 0 if zone in ("tropical", "warm") else (1 if zone == "temperate" else 2)
            else:
                region_rank = 0 if zone in ("cool", "temperate", "warm") else 2
            if zone == "cool":
                zone_rank = 0 if 4 <= zone_temp <= 18 else (1 if 0 <= zone_temp <= 24 else 2)
            elif zone == "warm":
                zone_rank = 0 if 18 <= zone_temp <= 32 else (1 if 12 <= zone_temp <= 35 else 2)
            elif zone == "tropical":
                zone_rank = 0 if zone_temp >= 20 else (1 if zone_temp >= 15 else 2)
            else:
                zone_rank = 0 if 10 <= zone_temp <= 28 else (1 if 5 <= zone_temp <= 31 else 2)
        climate_fit = (not cold and not heat and not frost and zone_rank == 0)
        climate_rank = 0 if climate_fit else (1 if (in_season and zone_rank <= 1 and not (cold and frost)) else 2)
        climate_rank = max(climate_rank, zone_rank, region_rank)
        editable = (not goals) or ("taste" in goals)
        ranked.append({
            "key": row["key"], "name": row["name"], "traits": row["traits"],
            "in_season": in_season, "climate_fit": climate_fit, "climate_rank": climate_rank,
            "edible": 1 if "taste" in row["traits"] else 0, "months": row["months"],
            "priority": recommendation.get("priority", 0),
            "common": common_crop_score(row["key"]),
            "match": len(goals.intersection(row["traits"])),
            "heated": heated_used, "zone": zone,
        })
    ranked.sort(key=lambda r: (
        not (r["in_season"] or r["climate_fit"]), -r["match"], -r["common"],
        r["climate_rank"], -(r["edible"] if editable else 0), -r["priority"], r["key"],
    ))
    return ranked, climate, winter_zone


from .crop_visibility import is_visible

class BalconyForm(forms.Form):
    city = forms.ChoiceField(label="所在城市", choices=NATIONAL_CITIES)
    month = forms.TypedChoiceField(label="计划开始月份", choices=[(n, f"{n} 月") for n in range(1, 13)], coerce=int)
    sun = forms.TypedChoiceField(label="每天大约直射光", choices=[(0, "少于 2 小时"), (2, "2–5 小时"), (6, "6 小时或更多")],
                                coerce=int)
    support = forms.BooleanField(label="能放较大的盆和稳固支架", required=False)
    mode = forms.ChoiceField(label="推荐偏好", choices=RECOMMENDATION_MODES.items(), required=False,
                             widget=forms.RadioSelect, initial="easy")
    goals = forms.MultipleChoiceField(label="我最在意", choices=GOALS, required=False,
                                      widget=forms.CheckboxSelectMultiple)


def planner(request):
    # The preset month follows local time. No address or location permission is needed.
    params = request.GET.copy() if request.GET else None
    if params is not None:
        params.setdefault("mode", "easy")
    form = BalconyForm(params, initial={"month": timezone.localdate().month, "sun": 2})
    cards, selected, plan, crop, home_fertilizer, home_care = [], None, None, None, None, ""
    province, province_summary = None, None
    climate, heated_city, winter_zone = None, False, None
    mode = "easy"
    if form.is_valid():
        values = form.cleaned_data
        mode = values["mode"] or "easy"
        goals = set(values["goals"])
        province = CITY_PROVINCE.get(values["city"])
        candidates = [row for row in balcony_index(province) if is_visible(row["key"])]
        # 该省窗口摘要：让"为什么排这些"可核对，不只是一个黑箱排序
        province_summary = {
            "province": province,
            "crops": len(candidates),
            "checked": sum(1 for row in candidates if row["source"] == "checked"),
            "default": sum(1 for row in candidates if row["source"] == "default"),
        }
        from .views import production_index
        production = production_index()
        climate = city_climate(values["city"], values["month"])
        month_temp = climate["temp"] if climate else None
        winter_zone = city_winter_zone(values["city"])
        heated_city = (province in HEATING_PROVINCES and values["month"] in (11, 12, 1, 2, 3))
        ranked = []
        for row in candidates:
            if values["sun"] < row["sun_min"] or (row["needs_support"] and not values["support"]):
                continue
            in_season = values["month"] in row["months"]
            recommendation = row["recommendation"].get(mode, {})
            profile = CROP_CLIMATE.get(row["key"], {})
            effective_temp = month_temp
            heated_used = False
            cold = heat = frost = False
            climate_note = ""
            zone, zone_rank, region_rank = "temperate", 1, 1
            if month_temp is not None:
                heated_used = bool(heated_city and profile.get("indoor_ok") and month_temp < profile.get("temp_min", 0))
                effective_temp = 18 if heated_used else month_temp
                cold = effective_temp < profile.get("temp_min", -99)
                heat = month_temp > profile.get("temp_max", 99)
                frost = (not heated_used) and month_temp < 5 and bool(profile.get("frost_tender"))
                zone = profile.get("zone", "temperate")
                if winter_zone in ("tropical", "subtropical"):
                    region_rank = 0 if zone in ("tropical", "warm") else (1 if zone == "temperate" else 2)
                else:
                    region_rank = 0 if zone in ("cool", "temperate", "warm") else 2
                zone_temp = effective_temp if effective_temp is not None else month_temp
                if zone == "cool":
                    zone_rank = 0 if 4 <= zone_temp <= 18 else (1 if 0 <= zone_temp <= 24 else 2)
                elif zone == "warm":
                    zone_rank = 0 if 18 <= zone_temp <= 32 else (1 if 12 <= zone_temp <= 35 else 2)
                elif zone == "tropical":
                    zone_rank = 0 if zone_temp >= 20 else (1 if zone_temp >= 15 else 2)
                else:
                    zone_rank = 0 if 10 <= zone_temp <= 28 else (1 if 5 <= zone_temp <= 31 else 2)
                if heated_used:
                    climate_note = f"{values['city']} {values['month']} 月均温 {month_temp:.1f}℃，按有暖气封闭阳台估算；开放阳台不适用"
                elif frost:
                    climate_note = f"{values['city']} {values['month']} 月均温 {month_temp:.1f}℃，有霜冻风险，需保温"
                elif cold:
                    climate_note = f"{values['city']} {values['month']} 月均温 {month_temp:.1f}℃，低于适温下限，需室内/保温"
                elif heat:
                    climate_note = f"{values['city']} {values['month']} 月均温 {month_temp:.1f}℃，高于适温上限，需遮阴/通风"
                else:
                    climate_note = f"{values['city']} {values['month']} 月均温 {month_temp:.1f}℃，在适温范围内"
            climate_fit = (not cold and not heat and not frost and zone_rank == 0)
            suitable = climate_fit and (in_season or not cold)
            climate_rank = 0 if climate_fit else (1 if (in_season and zone_rank <= 1 and not (cold and frost)) else 2)
            climate_rank = max(climate_rank, zone_rank)
            climate_rank = max(climate_rank, region_rank)
            ranked.append({
                "key": row["key"], "name": row["name"], "reason": row["reason"],
                "goal": production.get(row["key"], {}).get("balcony_goal"),
                "in_season": in_season, "climate_fit": climate_fit, "suitable": suitable, "climate_rank": climate_rank,
                "climate_note": climate_note, "heated": heated_used, "cold_risk": cold,
                "heat_risk": heat, "frost_risk": frost, "month_temp": month_temp, "zone": zone, "region_rank": region_rank,
                "match": len(goals.intersection(row["traits"])),
                "priority": recommendation.get("priority", 0),
                "recommendation_reason": recommendation.get("reason", ""),
                "months": row["months"],
                "region_featured": row["has_region_window"],
                "source": row["source"],
                "source_note": row.get("source_note", ""),
                "source_url": row.get("source_url", ""),
            })
        # 先看这个城市这个月的温度是否合适，再看参考月份和用户偏好。保留每条窗口的证据标记。
        source_rank = {"checked": 0, "default": 2}
        cards = sorted(ranked, key=lambda r: (
            r["climate_rank"], not (r["in_season"] or r["climate_fit"]), -r["priority"], -r["match"],
            source_rank.get(r["source"], 2), r["key"],
        ))[:5]
        from .crop_art import for_crop as crop_art, status_label as art_label
        for card in cards:
            art = crop_art(card["key"])
            card["art"] = art.get("asset") or ""
            card["art_label"] = art_label(art)
        selected = next((row for row in ranked if row["key"] == request.GET.get("plan")), None)
        if selected:
            key = selected["key"]
            plan = production.get(key)
            crop = Crop.objects.filter(pk=key).first()
            if crop:
                from .home_fertilizer import for_crop as home_fertilizer_for
                home_fertilizer = home_fertilizer_for(crop)
                from .home_fertilizer import rewrite_care
                home_care = rewrite_care((plan or {}).get("care", ""))
            else:
                home_fertilizer = None
                home_care = ""
    # 想种别的：在阳台页直接搜索任意作物，给出种植步骤（可能不在推荐窗口）。
    from .views import public_latest
    search_query = request.GET.get("q", "").strip()
    search_results, wanted, wanted_plan, wanted_protocols, wanted_guide, wanted_compost = [], None, None, [], None, None
    wanted_container, wanted_options, wanted_chosen_method = "", {}, None
    wanted_warning = ""
    if search_query:
        words = search_query.casefold()
        scoped = Crop.objects.filter(pk__in=__import__("opengrow.crop_catalogs", fromlist=["gardening_scope"]).gardening_scope()["crops"])
        for item in scoped:
            hay = " ".join([item.name, item.botanical or "", *(item.aliases or [])]).casefold()
            if words in hay:
                search_results.append(item)
            if len(search_results) >= 8:
                break
        wanted_key = request.GET.get("wanted", "")
        wanted = Crop.objects.filter(pk=wanted_key).first() if wanted_key else None
        if wanted:
            from .views import production_index
            wanted_plan = production_index().get(wanted.pk)
            from .plan_guides import guide_for
            from .compost_advice import (POT_COUNT, SEASON_LABELS, SETUP_LABELS, STAGE_LABELS,
                                         recommend_setup, scale_options)
            from .compost_guides import METHODS as COMPOST_METHODS
            wanted_guide = guide_for(wanted)
            w_setup = request.GET.get("wsetup", "pot")
            w_setup = w_setup if w_setup in SETUP_LABELS else "pot"
            w_scale = request.GET.get("wscale", "3")
            w_scale = w_scale if w_scale in POT_COUNT else "3"
            w_stage = request.GET.get("wstage", "planning")
            w_stage = w_stage if w_stage in STAGE_LABELS else "planning"
            w_season = request.GET.get("wseason", "new")
            w_season = w_season if w_season in SEASON_LABELS else "new"
            w_compost = request.GET.get("wcompost", "auto")
            if w_compost != "auto" and w_compost not in COMPOST_METHODS:
                w_compost = "auto"
            wanted_compost_options = [("auto", "系统建议")]
            wanted_compost_options += [(key, item["title"]) for key, item in COMPOST_METHODS.items()]
            wanted_options = {
                "setup": SETUP_LABELS, "scale": dict(scale_options(w_setup)),
                "stage": STAGE_LABELS, "season": SEASON_LABELS,
                "w_setup": w_setup, "w_scale": w_scale, "w_stage": w_stage, "w_season": w_season,
                "compost": wanted_compost_options, "w_compost": w_compost,
            }
            if w_setup == "pot":
                wanted_container = wanted_guide.get("potText", "标准盆")
            elif w_setup == "planter":
                wanted_container = "种植槽：深 20–30cm，长度按 60–120cm 选；确认底部排水和承重。"
            else:
                wanted_container = "直接种地上/小院：先确认排水、前茬、板结和污染历史。"
            try:
                wanted_compost = recommend_setup(wanted, w_stage, w_scale, w_season, w_setup)
            except Exception:
                wanted_compost = None
            wanted_chosen_method = COMPOST_METHODS.get(w_compost) if w_compost != "auto" else None
            if wanted_chosen_method:
                wanted_compost = dict(wanted_compost or {})
                wanted_compost.update({
                    "method_key": w_compost, "method": wanted_chosen_method,
                    "method_title": wanted_chosen_method["title"],
                    "amount": f"规模：{wanted_chosen_method['space']}；周期：{wanted_chosen_method['time']}",
                    "budget": wanted_chosen_method.get("cost", ""),
                    "why": wanted_chosen_method.get("subtitle", ""),
                })
            wanted_protocols = list(public_latest().filter(protocol__crop=wanted)[:1])
            balcony_crop = BalconyCrop.objects.filter(crop=wanted, active=True).prefetch_related("windows").first()
            if not balcony_crop:
                wanted_warning = "这个作物目前没有阳台参考窗口；以下是通用种植步骤，按当地天气和品种调整。"
            else:
                months = [w.months for w in balcony_crop.windows.all() if w.region == "default"]
                months = months[0] if months else []
                if form.is_valid() and form.cleaned_data["month"] not in months:
                    wanted_warning = f"参考窗口是 {months} 月；你选的月份不在窗口内，可以种，但要按更严格的条件执行。"

    query = request.GET.copy()
    query.pop("plan", None)
    query.pop("partial", None)
    query.pop("q", None)
    query.pop("wanted", None)
    query["mode"] = mode
    city_selected = form.cleaned_data.get("city", "") if form.is_valid() else request.GET.get("city", "")
    city_is_zhejiang = CITY_PROVINCE.get(city_selected) == "浙江省"
    context = {"form": form, "cities": CITIES, "cards": cards, "selected": selected,
               "plan": plan, "crop": crop, "home_fertilizer": home_fertilizer, "home_care": home_care,
               "query": query.urlencode(), "submitted": bool(request.GET),
               "province": province, "province_summary": province_summary, "city_points": CITY_POINTS,
               "city_selected": city_selected, "city_is_zhejiang": city_is_zhejiang,
               "city_climate": climate, "heated_city": heated_city, "winter_zone": winter_zone,
               "search_query": search_query, "search_results": search_results, "wanted": wanted,
               "wanted_plan": wanted_plan, "wanted_guide": wanted_guide,
               "wanted_compost": wanted_compost, "wanted_container": wanted_container,
               "wanted_options": wanted_options, "wanted_chosen_method": wanted_chosen_method,
               "wanted_protocols": wanted_protocols,
               "wanted_warning": wanted_warning,
               "mode_label": RECOMMENDATION_MODES[mode]}
    # 局部刷新只回结果片段；无 JS 时整页 GET 提交仍走完整模板。
    if request.GET.get("partial") == "1":
        return render(request, "balcony_results.html", context)
    return render(request, "balcony.html", context)
