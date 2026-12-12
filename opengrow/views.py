import csv
import io
import json
import uuid
from urllib.parse import urlsplit
from functools import lru_cache

import yaml
from django import forms as django_forms
from django.conf import settings
from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib.auth.forms import UserCreationForm
from django.core.exceptions import ValidationError
from django.db import connection, transaction
from django.db.models import Exists, OuterRef, Q, Subquery
from django.http import Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST, require_safe
from django.views.decorators.csrf import ensure_csrf_cookie
from django.contrib.auth import get_user_model

from django.utils import timezone
from django.core import serializers
from . import weather
from . import forms
from .crop_catalogs import (CATALOGS, CATEGORY_GROUP_MEMBERS, CATEGORY_GROUPS, FLOWER_GROUPS,
                            catalog_keys, flower_group_key, gardening_scope)
from .crop_visibility import visible_qs, is_visible
from . import analytics
from .intake import MAX_BYTES, parse_document, register_document
from .closure import record as ledger_record
from .models import (CommunityHelpReply, CommunityHelpRequest, Contribution, Crop, Evidence, Favorite, Feedback,
                     GuestProfile, Intake, Method, Protocol, ProtocolSourceScan, Source, Version, LearningActivity,
                     LearningObservation, GrowingSite, GrowingCycle, Trial, TrialPhoto, TrialWorseningDetail,
                     AnalyticsEvent)
from .protocols import (
    EDITABLE, FIELD_LABELS, SECTION_LABELS, STATUS, can_copy, can_view, empty_document,
    review_supplement, save_version, submit_supplement,
    document_for_use, home_gardening_conditions,
)


def public_latest():
    latest = Version.objects.filter(protocol=OuterRef("protocol_id")).order_by("-number").values("pk")[:1]
    return Version.objects.filter(
        protocol__visibility__in=["public", "preview"], document__licensing__visibility__in=["public", "preview"],
        pk=Subquery(latest),
    ).select_related(
        "protocol__crop", "protocol__method").order_by("-created")


def garden_versions():
    return public_latest().filter(home_gardening_conditions(), protocol__scene=Protocol.Scene.BALCONY,
                                  protocol__crop_id__in=gardening_scope()["crops"])


def regions():
    return sorted({value for value in garden_versions().values_list("document__region__province", flat=True) if value})


def filter_region(query, request):
    region = request.GET.get("region", "").strip()
    return (query.filter(document__region__province=region) if region else query), region


def version_for(request, key, number=None):
    protocol = get_object_or_404(Protocol.objects.select_related("crop", "method", "parent__protocol"), pk=key)
    if not can_view(protocol, request.user):
        raise Http404
    version = get_object_or_404(protocol.versions, number=number) if number else protocol.versions.first()
    if not version or not readable(version, request.user):
        raise Http404
    return version


def readable(version, user):
    return can_view(version.protocol, user) and (
        version.document["licensing"]["visibility"] != "private" or
        (user.is_authenticated and (user.is_staff or user.pk == version.protocol.owner_id)))


def home(request):
    return render(request, "home.html")

@lru_cache(maxsize=1)
def production_index():
    path = settings.BASE_DIR / "data" / "crop-production.json"
    return json.loads(path.read_text(encoding="utf-8"))


def crop_matches(crop, query):
    facts = production_index().get(crop.pk, {})
    terms = (crop.name, crop.botanical, *crop.aliases, *(facts.get(field, "") for field in (
        "family", "family_latin", "genus", "genus_latin", "scientific_name", "accepted_name")))
    return query.casefold() in " ".join(terms).casefold()


def gardening_scope_rows():
    return list(Crop.objects.filter(pk__in=gardening_scope()["crops"]).only("pk", "category"))


def crops(request):
    query = request.GET.get("q", "").strip()[:100]
    category = request.GET.get("category", "").strip()
    group = request.GET.get("group", "").strip()
    audience = request.GET.get("audience", "")
    if audience not in LearningActivity.Audience.values:
        audience = ""
    crops_query = visible_qs(Crop.objects.filter(pk__in=gardening_scope()["crops"])).order_by("-priority", "category", "name")
    catalog_key = request.GET.get("catalog", "")
    if catalog_key in CATALOGS:
        crops_query = crops_query.filter(pk__in=catalog_keys(catalog_key))
    else:
        catalog_key = ""
    valid_groups = FLOWER_GROUPS if catalog_key == "ornamental-flowers" else CATEGORY_GROUPS
    if group not in valid_groups:
        group = ""
    if group and catalog_key == "ornamental-flowers" and group in FLOWER_GROUPS:
        flower_keys = [row.pk for row in gardening_scope_rows() if flower_group_key(row.pk, row.category) == group]
        crops_query = crops_query.filter(pk__in=flower_keys)
    elif group:
        crops_query = crops_query.filter(category__in=CATEGORY_GROUP_MEMBERS[group])
    if audience:
        crops_query = crops_query.filter(learning_activities__audience=audience).distinct()
    rows = list(crops_query)
    categories = list(dict.fromkeys(row.category for row in sorted(rows, key=lambda row: row.category)))
    selected = [row for row in rows if (not category or row.category == category) and
                (not query or crop_matches(row, query))]
    # Landing directory: big catalog → coarse subcategory → crop list on click.
    overview = []
    all_rows = list(visible_qs(Crop.objects.filter(pk__in=gardening_scope()["crops"])).order_by("-priority", "category", "name"))
    for section_key, catalog_label in CATALOGS.items():
        allowed = set(catalog_keys(section_key))
        catalog_rows = [row for row in all_rows if row.pk in allowed]
        groups = []
        if section_key == "ornamental-flowers":
            for group_key, group_label in FLOWER_GROUPS.items():
                count = sum(1 for row in catalog_rows if flower_group_key(row.pk, row.category) == group_key)
                groups.append({"key": group_key, "label": group_label, "count": count})
        else:
            for group_key, group_label in CATEGORY_GROUPS.items():
                count = sum(1 for row in catalog_rows if row.category in CATEGORY_GROUP_MEMBERS[group_key])
                if count:
                    groups.append({"key": group_key, "label": group_label, "count": count})
        overview.append({"key": section_key, "label": catalog_label, "count": len(catalog_rows), "groups": groups})
    show_directory = not (query or category or group or audience)
    selected_section = next((section for section in overview if section["key"] == catalog_key), overview[0] if overview else None)
    return render(request, "crops.html", {"crops": selected, "q": query, "categories": categories, "category": category,
                                           "audiences": LearningActivity.Audience.choices, "audience": audience,
                                           "catalogs": CATALOGS, "catalog_key": catalog_key,
                                           "category_groups": FLOWER_GROUPS if catalog_key == "ornamental-flowers" else CATEGORY_GROUPS,
                                           "group": group,
                                           "overview": overview, "selected_section": selected_section,
                                           "show_directory": show_directory})


SCIENCE_FALLBACK = json.loads((settings.BASE_DIR / "data" / "crop-source-fallback.json").read_text(encoding="utf-8"))


def science_sources(crop, has_protocol):
    """科证法来源线索：已有协议不重复；无协议时展示已找到的标准/指南链接。

    这些只是待整理线索，不能当作已审核协议。找不到时返回空。
    """
    if has_protocol:
        return []
    scan = ProtocolSourceScan.objects.filter(crop=crop).first()
    items = []
    if scan:
        for row in scan.guides or []:
            items.append({"title": row.get("title", ""), "url": row.get("url", ""),
                          "scope": row.get("scope", ""), "kind": "指南"})
        for row in (scan.registry_candidates or [])[:3]:
            scope = " · ".join(x for x in (row.get("registry_region", ""), "地方标准候选") if x)
            items.append({"title": row.get("title", ""), "url": row.get("url", ""),
                          "scope": scope, "kind": "标准"})
    if not items and SCIENCE_FALLBACK.get(crop.pk):
        items.extend(SCIENCE_FALLBACK[crop.pk])
    if not items:
        # 同类作物来源作为检索线索，不冒充本作物来源。
        for other in ProtocolSourceScan.objects.filter(crop__category=crop.category).exclude(crop=crop)[:8]:
            for row in (other.guides or [])[:1]:
                items.append({"title": row.get("title", ""), "url": row.get("url", ""),
                              "scope": f"同类作物（{other.crop.name}）来源，仅作检索线索", "kind": "同类"})
            if items:
                break
    seen = set()
    result = []
    for item in items:
        if not item["title"] or not item["url"] or item["url"] in seen:
            continue
        seen.add(item["url"])
        result.append(item)
    return result[:5]


def crop_detail(request, key):
    if not is_visible(key):
        raise Http404
    from .method_variants import for_crop as planting_variants
    crop = get_object_or_404(Crop, pk=key)
    analytics.record(request, AnalyticsEvent.Kind.CROP_VIEW, crop_key=crop.pk)
    methods = Method.objects.all()
    # 科证法协议不分阳台/大田：作物页展示该作物全部公开/预览协议。
    all_versions, region = filter_region(public_latest().filter(protocol__crop=crop), request)
    available_methods = set(all_versions.values_list("protocol__method_id", flat=True))
    requested_method = request.GET.get("method")
    if requested_method:
        method = get_object_or_404(Method, pk=requested_method)
    else:
        # 默认落到三类方法里第一个有内容的；三类都有时默认科证法。
        selected_key = next((key for key in ("scientific", "personal", "supplement")
                             if key in available_methods), "scientific")
        method = methods.get(pk=selected_key)
    research = ProtocolSourceScan.objects.filter(crop=crop).first()
    registry_candidates, guides = [], []
    if research:
        garden_terms = ("阳台", "家庭园艺", "家庭栽培", "家庭小院", "盆栽", "盆花", "容器栽培")
        registry_candidates = [
            item for item in research.registry_candidates
            if item["status"] == "现行" and any(term in item["title"] for term in garden_terms)
        ]
        garden_source_ids = set(Source.objects.filter(
            scene=Source.Scene.BALCONY, pk__in=[item["source_id"] for item in research.guides],
        ).values_list("pk", flat=True))
        guides = [item for item in research.guides if item["source_id"] in garden_source_ids][:4]

    versions = list(all_versions)
    # 阳台种植卡（三维标签/日照/地区窗口及出处）
    from .models import BalconyCrop
    balcony = BalconyCrop.objects.filter(crop=crop, active=True).prefetch_related("windows").first()
    balcony_windows = []
    if balcony:
        rows = sorted(balcony.windows.all(), key=lambda w: (
            0 if w.source == "checked" else 1, 0 if w.region == "default" else 1, w.region))
        balcony_windows = [{"region": w.region, "months": w.months, "source": w.source,
                            "source_note": w.source_note, "source_url": w.source_url} for w in rows[:6]]
    # 环境与天气要点：从本作物协议原文汇总
    from .protocols import FIELD_LABELS
    env_keys = ["air_temperature", "soil_temperature", "germination_temperature", "frost_conditions",
                "rainfall_requirements", "humidity_requirements", "light_requirements",
                "soil_type", "soil_ph"]
    environment_facts, seen = [], set()
    for version in versions:
        env = version.document.get("environment") or {}
        for field in env_keys:
            value = env.get(field)
            if isinstance(value, dict):
                shown = value.get("original_value") or value.get("standard_value") or ""
                if value.get("min") is not None and value.get("max") is not None:
                    shown = shown or f"{value['min']}～{value['max']}"
            else:
                shown = value
            if shown not in (None, "") and (field, str(shown)) not in seen:
                seen.add((field, str(shown)))
                environment_facts.append((FIELD_LABELS.get(field, field), shown))
        seasonal = (version.document.get("timing") or {}).get("seasonal_conditions")
        if seasonal and ("季节与农时", str(seasonal)) not in seen:
            seen.add(("季节与农时", str(seasonal)))
            environment_facts.append(("季节与农时", seasonal))
    season_months = []
    season_region = ""
    season_source = "暂无参考窗口"
    season_source_note = ""
    season_source_url = ""
    if balcony_windows:
        selected_window = next((row for row in balcony_windows if row["region"] == "default"), balcony_windows[0])
        season_months = selected_window["months"]
        season_region = selected_window["region"] if selected_window["region"] != "default" else "通用"
        season_source = "有出处窗口" if selected_window["source"] == "checked" else "通用窗口，种前按当地天气核对"
        season_source_note = selected_window.get("source_note", "")
        season_source_url = selected_window.get("source_url", "")
    has_protocol = all_versions.filter(protocol__method_id="scientific").exists()
    sources = science_sources(crop, has_protocol)
    from .home_fertilizer import for_crop as home_fertilizer_for
    home_fertilizer = home_fertilizer_for(crop)
    return render(request, "crop.html", {"crop": crop, "method": method, "methods": methods,
        "home_fertilizer": home_fertilizer,
        "versions": all_versions.filter(protocol__method=method), "compare_count": all_versions.count(),
        "region": region, "regions": regions(), "production": production_index().get(crop.pk),
        "activities": crop.learning_activities.filter(audience="hobby"), "research_guides": guides,
        "balcony": balcony, "balcony_windows": balcony_windows,
        "environment_facts": environment_facts, "environment_protocols": len(versions),
        "registry_candidates": registry_candidates[:4], "registry_count": len(registry_candidates),
        "nutrient_profile": getattr(crop, "nutrient_profile", None),
        "season_months": season_months, "season_region": season_region, "season_source": season_source,
        "season_source_note": season_source_note, "season_source_url": season_source_url,
        "method_variants": planting_variants(crop.pk),
        "month_numbers": list(range(1, 13)), "current_month": timezone.localdate().month,
        "science_sources": sources, "has_protocol": has_protocol})


class LearningObservationForm(django_forms.ModelForm):
    class Meta:
        model = LearningObservation
        fields = ["observed_on", "notes"]
        labels = {"observed_on": "观察日期", "notes": "观察记录"}
        widgets = {"observed_on": django_forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"})}


@login_required
def learning_activity(request, key):
    activity = get_object_or_404(LearningActivity, pk=key)
    form = LearningObservationForm(
        request.POST if request.method == "POST" else None, initial={"observed_on": timezone.localdate()}
    )
    if request.method == "POST" and form.is_valid():
        item = form.save(commit=False)
        item.activity = activity
        item.author = request.user
        item.save()
        return redirect("learning_activity", key=key)
    return render(request, "learning_activity.html", {
        "activity": activity, "form": form, "observations": activity.observations.filter(author=request.user),
    })


def start_plan(request):
    """园艺小白向导：一次只问一个选择，逐页下一步，最后生成本茬计划。"""
    from .balcony import CITY_CLIMATE, CITY_PROVINCE, GOALS, NATIONAL_CITIES, balcony_index, city_climate, rank_crops
    from .crop_catalogs import gardening_scope
    from .models import BalconyCrop, Crop
    from .compost_advice import (POT_COUNT, SCALE_LABELS, SEASON_LABELS, SETUP_LABELS, STAGE_LABELS,
                                 recommend as recommend_compost, recommend_setup, scale_options)
    from .compost_guides import METHODS as COMPOST_METHODS
    from .plan_guides import POT_OPTIONS, guide_for, tasks_for, tasks_for_stage

    crop_choices = list(Crop.objects.filter(pk__in=gardening_scope()["crops"]).order_by("name"))
    crop_map = {item.pk: item for item in crop_choices}
    city = request.GET.get("city", "")
    if city not in CITY_CLIMATE:
        city = ""
    region_code = (request.GET.get("region_code") or "").strip()[:16]
    region_province = (request.GET.get("province") or "").strip()[:120]
    region_county = (request.GET.get("county") or "").strip()[:120]
    location_label = " · ".join(x for x in (region_province, region_county) if x)
    if not location_label and city:
        location_label = city
    climate_reference = city if region_county and city else ""
    sun_raw = request.GET.get("sun", "")
    sun = int(sun_raw) if sun_raw in ("0", "2", "6") else None
    support = request.GET.get("support", "")
    support = True if support == "1" else (False if support == "0" else None)
    setup = request.GET.get("setup", "")
    setup = setup if setup in SETUP_LABELS else ""
    goal_keys = dict(GOALS)
    raw_goals = request.GET.getlist("goals")
    if len(raw_goals) == 1 and "," in raw_goals[0]:
        raw_goals = raw_goals[0].split(",")
    goals = [key for key in raw_goals if key in goal_keys]
    try:
        month = int(request.GET.get("month", ""))
    except (TypeError, ValueError):
        month = None
    if month not in range(1, 13):
        month = None
    crop = crop_map.get(request.GET.get("crop", ""))
    scale = request.GET.get("scale", "")
    scale = scale if scale in POT_COUNT else ""
    stage = request.GET.get("stage", "")
    stage = stage if stage in STAGE_LABELS else ""
    season = request.GET.get("season", "")
    season = season if season in SEASON_LABELS else ""
    pot = request.GET.get("pot", "")
    pot = pot if pot in [row[0] for row in POT_OPTIONS] else ""
    soil = request.GET.get("soil", "")
    soil = soil if soil in ("mix", "bag", "custom") else ""
    compost = request.GET.get("compost", "")
    compost_valid = {"use", "make", "none", *COMPOST_METHODS.keys()}
    compost = compost if compost in compost_valid else ""
    compost_confirmed = request.GET.get("compost_confirmed") == "1"
    guide = guide_for(crop) if crop else None
    method_keys = [row[0] for row in guide["methods"]] if guide else []
    method = request.GET.get("method", "")
    method = method if method in method_keys else ""

    step = "city"
    if city:
        step = "goals"
    if city and goals:
        step = "sun"
    if city and goals and sun is not None:
        step = "support"
    if city and goals and sun is not None and support is not None:
        step = "setup"
    if city and goals and sun is not None and support is not None and setup:
        step = "month"
    if city and goals and sun is not None and support is not None and setup and month and not crop:
        step = "crop"
    if city and goals and sun is not None and support is not None and setup and month and crop:
        step = "scale"
    if city and sun is not None and support is not None and month and crop and scale:
        step = "stage"
    if city and sun is not None and support is not None and month and crop and scale and stage:
        step = "season"
    if city and goals and sun is not None and support is not None and setup and month and crop and scale and stage and season:
        step = "soil" if setup == "ground" else "pot"
    if city and goals and sun is not None and support is not None and setup and month and crop and scale and stage and season and (setup == "ground" or pot):
        step = "soil"
    if city and goals and sun is not None and support is not None and setup and month and crop and scale and stage and season and (setup == "ground" or pot) and soil:
        step = "compost"
    if city and goals and sun is not None and support is not None and setup and month and crop and scale and stage and season and (setup == "ground" or pot) and soil and compost:
        step = "method"
        if compost in COMPOST_METHODS and not compost_confirmed:
            step = "compost_detail"
    if (city and goals and sun is not None and support is not None and setup and month and crop and scale and stage and season and (setup == "ground" or pot) and soil and compost and method
            and (compost not in COMPOST_METHODS or compost_confirmed)):
        step = "result"

    params = {}
    if city: params["city"] = city
    if region_code: params["region_code"] = region_code
    if region_province: params["province"] = region_province
    if region_county: params["county"] = region_county
    if sun is not None: params["sun"] = str(sun)
    if support is not None: params["support"] = "1" if support else "0"
    if setup: params["setup"] = setup
    if month: params["month"] = str(month)
    if goals: params["goals"] = ",".join(goals)
    if crop: params["crop"] = crop.pk
    if scale: params["scale"] = scale
    if stage: params["stage"] = stage
    if season: params["season"] = season
    if pot: params["pot"] = pot
    if soil: params["soil"] = soil
    if compost: params["compost"] = compost
    if compost in COMPOST_METHODS and compost_confirmed: params["compost_confirmed"] = "1"
    if method: params["method"] = method

    recommendations = []
    if step == "crop":
        ranked, _, _ = rank_crops(city, month, sun, support, mode="easy", goals=set(goals))
        prod = production_index()
        recommendations = []
        for item in ranked[:6]:
            crop_obj = crop_map.get(item["key"])
            if not crop_obj:
                continue
            guide_item = guide_for(crop_obj)
            method_label = next((label for key, label, detail in guide_item["methods"] if key == guide_item["recommend"]), "")
            how = (prod.get(item["key"]) or {}).get("planting") or guide_item.get("care") or guide_item.get("planting", "")
            recommendations.append({
                "key": item["key"], "name": item["name"], "category": crop_obj.category,
                "months": item["months"], "in_season": item["in_season"],
                "pot": guide_item.get("potText", ""), "method": method_label,
                "how": how, "care": guide_item.get("care", ""),
            })

    macro_stage = 1
    if step in ("goals", "sun", "support", "setup", "month"):
        macro_stage = 2
    elif step == "crop":
        macro_stage = 3
    elif step in ("scale", "stage", "season", "pot", "soil", "compost", "compost_detail", "method", "result"):
        macro_stage = 4
    from urllib.parse import urlencode
    drop_by_step = {
        "goals": "city", "sun": "goals", "support": "sun", "setup": "support",
        "month": "setup", "crop": "month",
        "scale": "crop", "stage": "scale", "season": "stage",
        "pot": "season", "soil": "pot", "compost": "soil", "compost_detail": "compost",
        "method": "method", "result": "method",
    }
    back_url = reverse("home")
    if step == "goals" and (region_code or region_province):
        back_url = reverse("map_explore")
    elif step != "city":
        back_params = dict(params)
        if step == "sun":
            back_params = {}
        else:
            back_params.pop(drop_by_step.get(step, ""), None)
        if step == "method":
            back_params.pop("compost_confirmed", None)
        back_url = reverse("start_plan")
        if back_params:
            back_url += "?" + urlencode(back_params)
    profile = getattr(crop, "nutrient_profile", None)
    recommendation = recommend_setup(crop, stage, scale, season, setup or "pot") if crop and stage and scale and season else None
    tasks = tasks_for_stage(guide, stage) if guide and stage else (tasks_for(guide) if guide else [])
    climate = city_climate(city, month) if city and month else None
    return render(request, "start_plan.html", {
        "back_url": back_url,
        "step": step, "params": params, "cities": NATIONAL_CITIES,
        "city": city, "sun": sun, "support": support, "month": month,
        "region_code": region_code, "region_province": region_province, "region_county": region_county,
        "location_label": location_label, "climate_reference": climate_reference, "macro_stage": macro_stage,
        "crop": crop, "crop_choices": crop_choices, "guide": guide,
        "pot": pot, "soil": soil, "compost": compost, "method": method,
        "pot_options": POT_OPTIONS, "recommendations": recommendations,
        "compost_options": [{"key": key, "title": value["title"], "subtitle": value["subtitle"]} for key, value in COMPOST_METHODS.items()],
        "compost_methods": COMPOST_METHODS,
        "compost_method": COMPOST_METHODS.get(compost) if compost else None,
        "setup": setup, "setup_label": SETUP_LABELS.get(setup, ""),
        "recommendation": recommendation,
        "scale": scale, "stage": stage, "season": season,
        "scale_options": scale_options(setup or "pot"), "stage_options": list(STAGE_LABELS.items()),
        "goals": goals, "goal_options": GOALS, "goal_labels": [goal_keys[key] for key in goals],
        "season_options": list(SEASON_LABELS.items()),
        "profile": profile, "tasks": tasks, "climate": climate,
        "protocol_url": "",
    })


def plan_all(request):
    return redirect("start_plan")


def plan_demo(request):
    return redirect("start_plan")


def compost_method(request, method):
    from .compost_guides import METHODS
    data = METHODS.get(method)
    if not data:
        raise Http404
    return render(request, "compost_method.html", {"method": data})


def soil_game(request):
    from .balcony import CITY_PROVINCE, NATIONAL_CITIES, balcony_index
    crop_choices = list(Crop.objects.filter(pk__in=gardening_scope()["crops"]).order_by("name"))
    crop_map = {crop.pk: crop for crop in crop_choices}
    month = timezone.localdate().month
    try:
        month = int(request.GET.get("month", month))
    except (TypeError, ValueError):
        month = timezone.localdate().month
    if month not in range(1, 13):
        month = timezone.localdate().month
    try:
        sun = int(request.GET.get("sun", 2))
    except (TypeError, ValueError):
        sun = 2
    if sun not in (0, 2, 6):
        sun = 2
    city = request.GET.get("city", "").strip()
    city_province = CITY_PROVINCE.get(city, "")
    city_selected = city if city_province else ""
    recommendations = []
    if city_selected:
        rows = balcony_index(city_province)
        candidates = []
        for row in rows:
            if row["sun_min"] > sun:
                continue
            crop = crop_map.get(row["key"])
            if crop is None:
                continue
            candidates.append({
                "key": row["key"], "name": row["name"], "category": crop.category,
                "in_season": month in row["months"], "months": row["months"],
                "reason": row["reason"], "source": row["source"],
            })
        candidates.sort(key=lambda item: (not item["in_season"], item["name"]))
        recommendations = candidates[:8]
    crop = Crop.objects.filter(pk=request.GET.get("crop", "")).first()
    return render(request, "soil_game.html", {
        "crop": crop,
        "cities": NATIONAL_CITIES,
        "months": list(range(1, 13)),
        "city_selected": city_selected,
        "city_province": city_province,
        "month": month,
        "sun": sun,
        "recommendations": recommendations,
        "crop_choices": [{"key": row.pk, "name": row.name, "category": row.category} for row in crop_choices],
    })


def catalog(request):
    # 园艺协议库只列阳台/小院；大田协议只在对应作物页展示。
    from .crop_catalogs import gardening_scope
    rows, region = filter_region(garden_versions(), request)
    method = request.GET.get("method", "")
    if method:
        rows = rows.filter(protocol__method_id=method)
    from .models import Crop
    scope = gardening_scope()["crops"]
    total_crops = Crop.objects.filter(pk__in=scope).count()
    covered = Protocol.objects.filter(crop_id__in=scope, method_id="scientific").values("crop_id").distinct().count()
    return render(request, "catalog.html", {"versions": rows, "region": region, "regions": regions(),
                                            "methods": Method.objects.all(), "method_key": method,
                                            "total_crops": total_crops, "covered_crops": covered,
                                            "uncovered_crops": total_crops - covered})


def display(value):
    if value is None:
        return "未记录"
    if isinstance(value, bool):
        return "是" if value else "否"
    if isinstance(value, dict):
        if "original_value" in value:
            original = " ".join(str(x) for x in (value["original_value"], value["original_unit"]) if x)
            normalized = value["standard_value"]
            if normalized is None and value["min"] is not None and value["max"] is not None:
                normalized = f"{value['min']}～{value['max']}"
            standardized = " ".join(str(x) for x in (normalized, value["standard_unit"]) if x is not None)
            value_text = " · ".join(dict.fromkeys(text for text in (original, standardized) if text))
            return " · ".join(part for part in (value_text, value["conditions"], value["notes"]) if part) or "未记录"
        dates = " 至 ".join(part for part in (value.get("start_date"), value.get("end_date")) if part)
        months = "、".join(f"{month}月" for month in value.get("months") or [])
        return " · ".join(x for x in (value.get("description") or dates or months, value.get("conditions")) if x) or "未记录"
    if isinstance(value, list):
        return "、".join(str(x) for x in value) or "未记录"
    return STATUS.get(value, value) if isinstance(value, str) else str(value)


def detail(request, key, number=None):
    version = version_for(request, key, number)
    protocol = version.protocol
    locators = {}
    for item in version.evidence.select_related("source"):
        locators.setdefault(item.field, []).append(item)
    sections = []
    for section in (*EDITABLE[:-1], "verification", "licensing"):
        fields = version.document[section]
        values = []
        for field, value in fields.items():
            if field in {"longitude", "latitude"} and request.user.pk != protocol.owner_id:
                continue
            if value is not None or (value is None and field in {"soil_type", "soil_ph", "growing_days",
                                                                "irrigation_requirements", "planting_density"}):
                values.append((FIELD_LABELS.get(field, field), display(value), locators.get(f"{section}.{field}", [])))
        if values:
            sections.append((SECTION_LABELS[section], values))
    history = [row for row in protocol.versions.all() if readable(row, request.user)]
    previous = version.previous if version.previous and readable(version.previous, request.user) else None
    changes = []
    if previous:
        for group in EDITABLE[:-1]:
            for field, value in version.document[group].items():
                before = previous.document[group][field]
                if before != value:
                    changes.append((FIELD_LABELS.get(field, field), display(before), display(value)))
        if version.document["steps"] != previous.document["steps"]:
            changes.append(("种植步骤", len(previous.document["steps"]), len(version.document["steps"])))
        if version.document["protocol_title"] != previous.document["protocol_title"]:
            changes.append(("协议标题", previous.document["protocol_title"], version.document["protocol_title"]))
    contribution = Contribution.objects.select_related("base__protocol").filter(supplement=protocol).first()
    parent = protocol.parent if protocol.parent and readable(protocol.parent, request.user) else None
    trials = (version.trials.filter(author=request.user).annotate(has_photo=Exists(TrialPhoto.objects.filter(
        trial_id=OuterRef("pk")))).prefetch_related("harvests__listing").order_by("-date")
              if request.user.pk and request.user.pk == protocol.owner_id else [])
    favorite = request.user.is_authenticated and Favorite.objects.filter(user=request.user, protocol=protocol).exists()
    from .home_fertilizer import for_crop as home_fertilizer_for
    home_fertilizer = home_fertilizer_for(protocol.crop)
    return render(request, "detail.html", {"v": version, "p": protocol, "sections": sections, "home_fertilizer": home_fertilizer,
        "history": history, "changes": changes, "previous": previous, "parent": parent, "evidence": locators,
        "step_evidence": locators.get("steps", []), "copy_allowed": can_copy(version) and protocol.method_id != "supplement",
        "contribution": contribution, "trials": trials, "favorite": favorite})


def compare(request, key):
    crop = get_object_or_404(Crop, pk=key)
    options, region = filter_region(garden_versions().filter(protocol__crop=crop), request)
    options = list(options)
    chosen = set(request.GET.getlist("v"))
    selected = ([v for v in options if str(v.pk) in chosen] if chosen else options[:2])[:4]
    keys = [("region", "province"), ("region", "regional_description"), ("timing", "sowing_window"),
        ("timing", "transplanting_window"), ("timing", "harvest_window"), ("cultivation", "cultivation_type"),
        ("planting", "planting_density"), ("planting", "sowing_depth"), ("planting", "plant_spacing"),
        ("planting", "row_spacing"), ("environment", "soil_type"), ("environment", "soil_ph"),
        ("management", "irrigation_requirements"), ("management", "fertilization_plan"),
        ("harvest", "maturity_indicators"), ("verification", "evidence_type"), ("verification", "verification_status")]
    matrix = [(FIELD_LABELS.get(field, field), [display(v.document[group][field]) for v in selected])
              for group, field in keys]
    return render(request, "compare.html", {"crop": crop, "options": options, "selected": selected,
                                             "matrix": matrix, "region": region})


def sources(request):
    q = request.GET.get("q", "").strip()[:100]
    rows = Source.objects.filter(scene=Source.Scene.BALCONY).order_by("kind", "title")
    if q:
        rows = rows.filter(Q(title__icontains=q) | Q(standard_number__icontains=q) | Q(region__icontains=q))
    return render(request, "sources.html", {"sources": rows, "q": q})


def _safe_next(value):
    value = (value or "").strip()
    if not value.startswith("/") or value.startswith("//") or "\\" in value or "\x00" in value:
        return ""
    return value


def _guest_site_for(user):
    return GrowingSite.objects.filter(owner=user).order_by("pk").first()


@require_POST
def try_now(request):
    """一键体验：创建一次性账号并建立独立的浏览器会话。

    Every click creates a fresh user. Guests never share records with each
    other or with the internal demo account.
    """
    next_url = _safe_next(request.POST.get("next"))
    if request.user.is_authenticated:
        if next_url:
            return redirect(next_url)
        if getattr(request.user, "guest_profile", None):
            return redirect("quick_plan")
        return redirect("mine")
    User = get_user_model()
    username = f"guest-{uuid.uuid4().hex[:14]}"
    user = User.objects.create_user(username=username, password=None)
    user.set_unusable_password()
    user.save(update_fields=["password"])
    GuestProfile.objects.create(user=user)
    login(request, user, backend="django.contrib.auth.backends.ModelBackend")
    analytics.record(request, AnalyticsEvent.Kind.GUEST_START)
    return redirect(next_url or "quick_plan")


def public_beta(request):
    return render(request, "public_beta.html")


def how_to(request):
    return render(request, "how_to.html")


def health(request):
    """Small unauthenticated liveness check for external monitoring."""
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
        from django.db.migrations.executor import MigrationExecutor
        executor = MigrationExecutor(connection)
        plan = executor.migration_plan(executor.loader.graph.leaf_nodes())
    except Exception:
        return JsonResponse({"ok": False, "database": False}, status=503)
    return JsonResponse({"ok": True, "database": True, "pending_migrations": len(plan)},
                        status=200 if not plan else 503)


def sitemap(request):
    paths = [reverse("home"), reverse("map_explore"), reverse("crops"), reverse("knowledge"),
             reverse("community"), reverse("how_to"), reverse("public_beta"), reverse("sources")]
    for crop in Crop.objects.filter(pk__in=visible_qs(Crop.objects.all()).values("pk")).order_by("pk"):
        paths.append(reverse("crop", args=[crop.pk]))
    base = request.build_absolute_uri("/").rstrip("/")
    lines = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for path in paths:
        lines.append(f"<url><loc>{base}{path}</loc></url>")
    lines.append("</urlset>")
    return HttpResponse("\n".join(lines), content_type="application/xml")


def robots(request):
    base = request.build_absolute_uri("/").rstrip("/")
    return HttpResponse(f"User-agent: *\nAllow: /\nSitemap: {base}/sitemap.xml\n",
                        content_type="text/plain")


def manifest(request):
    return JsonResponse({
        "name": "知耕 OpenGrow", "short_name": "知耕", "description": "家庭种植指南、城市当季推荐和阳台种植方案",
        "start_url": "/", "scope": "/", "display": "standalone",
        "background_color": "#f6f0e2", "theme_color": "#234630",
        "icons": [
            {"src": "/static/icon-192.png?v=20261212", "sizes": "192x192", "type": "image/png"},
            {"src": "/static/icon-512.png?v=20261212", "sizes": "512x512", "type": "image/png", "purpose": "any maskable"},
        ],
    }, content_type="application/manifest+json")


def service_worker(request):
    body = """const CACHE = 'opengrow-v1';
const OFFLINE = '/offline/';
self.addEventListener('install', event => {
  event.waitUntil(caches.open(CACHE).then(cache => cache.addAll([OFFLINE, '/static/icon-192.png?v=20261212'])).then(() => self.skipWaiting()));
});
self.addEventListener('activate', event => {
  event.waitUntil(caches.keys().then(keys => Promise.all(keys.filter(k => k !== CACHE).map(k => caches.delete(k)))).then(() => self.clients.claim()));
});
self.addEventListener('fetch', event => {
  const req = event.request;
  if (req.method !== 'GET') return;
  if (req.mode === 'navigate') {
    event.respondWith(fetch(req).then(res => { const copy = res.clone(); caches.open(CACHE).then(c => c.put(req, copy)); return res; }).catch(() => caches.match(req).then(hit => hit || caches.match(OFFLINE))));
    return;
  }
  if (new URL(req.url).origin === location.origin) {
    event.respondWith(caches.match(req).then(hit => hit || fetch(req).then(res => { const copy = res.clone(); caches.open(CACHE).then(c => c.put(req, copy)); return res; })));
  }
});
"""
    response = HttpResponse(body, content_type="application/javascript")
    response["Service-Worker-Allowed"] = "/"
    return response


def offline(request):
    return render(request, "offline.html")


@ensure_csrf_cookie
def feedback(request):
    initial = {"kind": request.GET.get("kind", Feedback.Kind.FEEDBACK)}
    if initial["kind"] not in Feedback.Kind.values:
        initial["kind"] = Feedback.Kind.FEEDBACK
    form = forms.FeedbackForm(request.POST or None, initial=initial)
    if request.method == "POST" and form.is_valid():
        item = form.save(commit=False)
        if request.user.is_authenticated:
            item.user = request.user
        raw_page = (request.POST.get("page_url") or request.GET.get("page") or "").strip()
        page_path = urlsplit(raw_page).path if raw_page.startswith("/") else ""
        if not page_path.startswith("/") or page_path.startswith("//"):
            page_path = ""
        item.page_url = page_path[:300]
        item.save()
        analytics.record(request, AnalyticsEvent.Kind.FEEDBACK, path=item.page_url)
        messages.success(request, "已收到。谢谢你把问题写具体，我们会按类型处理。")
        return redirect("feedback")
    return render(request, "feedback.html", {"form": form})


def _ops_allowed(user):
    return user.is_authenticated and (user.is_staff or user.has_perm("opengrow.view_ops_stats"))


@user_passes_test(_ops_allowed)
def ops_stats(request):
    stats = analytics.summary(14)
    names = dict(Crop.objects.filter(pk__in=[row["crop_key"] for row in stats["top_crops"]]).values_list("pk", "name"))
    for row in stats["top_crops"]:
        row["name"] = names.get(row["crop_key"], row["crop_key"])
    return render(request, "ops_stats.html", {"stats": stats,
                                               "feedback_recent": Feedback.objects.all()[:12]})


def signup(request):
    if request.user.is_authenticated:
        return redirect("mine")
    form = UserCreationForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        login(request, form.save())
        analytics.record(request, AnalyticsEvent.Kind.REGISTRATION)
        return redirect("mine")
    return render(request, "form.html", {"form": form, "title": "创建知耕账户", "submit": "创建账户"})


@login_required
def mine(request):
    from .models import GardenDiary, GrowingSite
    diaries_qs = GardenDiary.objects.filter(owner=request.user)
    sites_qs = GrowingSite.objects.filter(owner=request.user).order_by("kind", "name")
    has_cycle = GrowingSite.objects.filter(owner=request.user, cycles__isnull=False).exists()
    return render(request, "mine.html", {
        "has_cycle": has_cycle,
        "versions": [p.versions.first() for p in Protocol.objects.filter(
            owner=request.user, method_id="personal").select_related("crop", "method").prefetch_related("versions")],
        "favorites": [row.protocol.versions.first() for row in Favorite.objects.filter(user=request.user)
                      .select_related("protocol__crop", "protocol__method").prefetch_related("protocol__versions")
                      if can_view(row.protocol, request.user)],
        "diaries": diaries_qs.select_related("crop")[:8],
        "diaries_count": diaries_qs.count(),
        "sites": sites_qs[:8],
        "sites_count": sites_qs.count(),
    })


@login_required
def account_password(request):
    from django.contrib.auth.forms import PasswordChangeForm
    from django.contrib.auth import update_session_auth_hash
    if getattr(request.user, "guest_profile", None):
        messages.info(request, "体验账号没有可用密码；先设账号再改密码。")
        return redirect("keep_account")
    form = PasswordChangeForm(request.user, request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        update_session_auth_hash(request, user)
        messages.success(request, "密码已更新。")
        return redirect("account_settings")
    return render(request, "account_password.html", {"form": form})


@login_required
def account_settings(request):
    from .models import GardenDiary, GrowingSite, CompostBatch, Trial
    return render(request, "account_settings.html", {
        "diary_count": GardenDiary.objects.filter(owner=request.user).count(),
        "site_count": GrowingSite.objects.filter(owner=request.user).count(),
        "compost_count": CompostBatch.objects.filter(owner=request.user).count(),
        "trial_count": Trial.objects.filter(author=request.user).count(),
    })


@login_required
@require_POST
def account_delete(request):
    from .models import Favorite, GardenDiary, GuestProfile
    user = request.user
    if request.POST.get("confirm") != "1":
        messages.error(request, "请先确认注销。")
        return redirect("account_settings")
    if not getattr(user, "guest_profile", None) and not user.check_password(request.POST.get("password") or ""):
        messages.error(request, "密码不正确，账号没有变动。")
        return redirect("account_settings")
    old_name = user.username
    with transaction.atomic():
        GardenDiary.objects.filter(owner=user).delete()
        Favorite.objects.filter(user=user).delete()
        GuestProfile.objects.filter(user=user).delete()
        Feedback.objects.create(kind=Feedback.Kind.FEEDBACK,
                                message=f"账号注销：{old_name} (user id {user.pk})",
                                page_url="/account/")
        user.is_active = False
        user.username = f"deleted-{uuid.uuid4().hex[:12]}"
        user.email = ""
        user.first_name = ""
        user.last_name = ""
        user.set_unusable_password()
        user.save(update_fields=["is_active", "username", "email", "first_name", "last_name", "password"])
    logout(request)
    messages.success(request, "账号已注销。个人日记和收藏已删除；被公开知识引用的记录已匿名保留。")
    return redirect("home")


def _dump(queryset):
    import json as _json
    return _json.loads(serializers.serialize("json", queryset))


@login_required
def account_export(request):
    from django.db.models import Q
    from .models import (CompostApplication, CompostBatch, DiaryEntry, Favorite, Feedback, GardenDiary,
                         GrowingCycle, GrowingOperation, GrowingSite, Issue, LearningObservation, Protocol,
                         SoilRecord, Trial, Version)
    from django.utils import timezone as _tz
    user = request.user
    payload = {
        "exported_at": _tz.now().isoformat(),
        "account": {"username": user.username, "email": user.email, "date_joined": user.date_joined.isoformat(),
                    "is_guest": bool(getattr(user, "guest_profile", None))},
        "sites": _dump(GrowingSite.objects.filter(owner=user)),
        "soil_records": _dump(SoilRecord.objects.filter(site__owner=user)),
        "cycles": _dump(GrowingCycle.objects.filter(site__owner=user)),
        "operations": _dump(GrowingOperation.objects.filter(cycle__site__owner=user)),
        "diaries": _dump(GardenDiary.objects.filter(owner=user)),
        "diary_entries": _dump(DiaryEntry.objects.filter(diary__owner=user)),
        "trials": _dump(Trial.objects.filter(author=user)),
        "compost_batches": _dump(CompostBatch.objects.filter(owner=user)),
        "compost_applications": _dump(CompostApplication.objects.filter(batch__owner=user)),
        "favorites": _dump(Favorite.objects.filter(user=user)),
        "feedback": _dump(Feedback.objects.filter(user=user)),
        "learning_observations": _dump(LearningObservation.objects.filter(author=user)),
        "protocols": _dump(Protocol.objects.filter(owner=user)),
        "versions": _dump(Version.objects.filter(author=user)),
        "issues": _dump(Issue.objects.filter(reporter=user)),
    }
    response = JsonResponse(payload, json_dumps_params={"ensure_ascii": False, "indent": 2})
    stamp = timezone.localdate().isoformat()
    response["Content-Disposition"] = f'attachment; filename="opengrow-account-{stamp}.json"'
    return response


def keep_account(request):
    from django.contrib.auth import update_session_auth_hash
    if not getattr(request.user, "guest_profile", None):
        messages.info(request, "你已经在使用正式账号。")
        return redirect("mine")
    form = forms.KeepAccountForm(request.POST or None, user=request.user)
    if request.method == "POST" and form.is_valid():
        user = request.user
        user.username = form.cleaned_data["username"]
        user.set_password(form.cleaned_data["password1"])
        user.save(update_fields=["username", "password"])
        GuestProfile.objects.filter(user=user).delete()
        update_session_auth_hash(request, user)
        messages.success(request, "体验记录已保留，之后可以用新账号登录。")
        return redirect("mine")
    return render(request, "keep_account.html", {"form": form})


@login_required
def my_diaries(request):
    from .models import GardenDiary
    rows = GardenDiary.objects.filter(owner=request.user).select_related("crop").order_by("-planted_on", "-pk")
    return render(request, "my_diaries.html", {"diaries": rows})


def form_response(request, form, title, submit, **context):
    return render(request, "form.html", {"form": form, "title": title, "submit": submit, **context})


@login_required
def personal(request, key=None, number=None, copy=False, crop_key=None):
    crop = get_object_or_404(Crop, pk=crop_key) if crop_key else None
    crop_facts = production_index().get(crop.pk) if crop else None
    city = request.GET.get("balcony_city", "")
    if crop and city:
        from .balcony import CITIES
        if city not in {name for name, _, _ in CITIES}:
            city = ""
    base = version_for(request, key, number) if key else None
    if copy and (not base or base.protocol.method_id == "supplement" or not can_copy(base)):
        raise Http404
    try:
        site_key = int(request.GET.get("growing_site", "0"))
    except ValueError:
        raise Http404 from None
    growing_site = get_object_or_404(GrowingSite, pk=site_key, owner=request.user) if site_key else None
    original = base.protocol if base and not copy else None
    if original and (original.owner_id != request.user.pk or original.method_id != "personal"):
        raise Http404
    initial = {}
    if base:
        d = base.document
        initial = {"title": f"{d['protocol_title'][:246]} · 我的方案" if copy else d["protocol_title"],
                   "crop": base.protocol.crop_id, "region": d["region"]["province"],
                   "description": d["region"]["regional_description"],
                   "data": {k: d[k] for k in EDITABLE}, "public": bool(original and original.visibility == "public"),
                   "copy_allowed": bool(original and can_copy(base))}
    if crop:
        initial.update(title=f"{crop.name} · 我的试种", crop=crop.pk)
    if city and crop:
        initial.update(region="浙江省", description="家庭阳台盆栽")
    if crop_facts:
        initial["data"] = {"steps": [
            {"title": "准备与播栽", "instructions": crop_facts["planting"]},
            {"title": "田间管理", "instructions": crop_facts["care"]},
            {"title": "采收与处理", "instructions": crop_facts["harvest"]},
            {"title": "记录结果", "instructions": crop_facts.get("observe", "记录首花、首采日期与实际收成。")},
        ]}
        if city:
            initial["data"]["region"] = {"city": city}
    if growing_site and copy:
        initial["region"] = growing_site.province
        initial["data"]["region"] = {
            **initial["data"]["region"],
            "city": growing_site.city or None,
            "county": growing_site.county or None,
        }
    form = forms.PersonalForm(request.POST or None, initial=initial)
    form.fields["crop"].disabled = bool(base or crop)
    if request.method == "POST" and form.is_valid():
        data = form.cleaned_data
        try:
            with transaction.atomic():
                protocol = (Protocol.objects.select_for_update().get(pk=original.pk) if original else
                            Protocol.objects.create(
                                crop=data["crop"], method_id="personal", owner=request.user, parent=base,
                                scene=Protocol.Scene.FIELD if growing_site and growing_site.kind == GrowingSite.Kind.FARM
                                else base.protocol.scene if base else Protocol.Scene.BALCONY,
                            ))
                protocol.visibility = "public" if data["public"] else "private"
                protocol.save(update_fields=["visibility"])
                content = empty_document()
                edited = data["data"] if data["data"] is not None else initial.get("data", {})
                if not isinstance(edited, dict) or set(edited) - set(EDITABLE):
                    raise ValidationError("OGP 编辑区仅允许协议参数与步骤。")
                for group, value in edited.items():
                    if group == "steps":
                        content[group] = value
                    elif isinstance(value, dict):
                        content[group].update(value)
                    else:
                        raise ValidationError(f"{group} 应为对象。")
                content["region"].update(province=data["region"] or None, regional_description=data["description"] or None)
                content.update(protocol_title=data["title"], variety_id=base.document["variety_id"] if base else None)
                content["verification"].update(review_status="personal", verification_status="unverified",
                                                 evidence_type="personal")
                licensed = not copy or (base.document["licensing"]["redistribution_allowed"] is True)
                if original and original.parent_id:
                    licensed = original.parent.document["licensing"]["redistribution_allowed"] is True
                if data["public"] and not licensed:
                    raise ValidationError("原协议授权未允许重新分发。请保存为私密方案。")
                content["licensing"].update(license_type="作者许可复制与修改" if data["copy_allowed"] else "未开放再许可",
                    modification_allowed=data["copy_allowed"], redistribution_allowed=data["public"] and data["copy_allowed"],
                    attribution_required=True if data["copy_allowed"] else None)
                result = save_version(protocol, content, request.user, expected=base.pk if original else None,
                                      inherit=base, change=data["notes"] or "保存个人种植方案")
            if copy and base is not None:
                ledger_record(request.user, "fork", "protocol", protocol.pk, note=f"复制自 v{base.number}")
            messages.success(request, f"个人种植法已保存为 v{result.number}。")
            if growing_site:
                from django.urls import reverse
                return redirect(f"{reverse('growing_cycle_new', args=[growing_site.pk])}?version={result.pk}")
            return redirect("version", key=protocol.pk, number=result.number)
        except ValidationError as error:
            form.add_error(None, error)
    return form_response(request, form, "复制为自种法" if copy else "编辑自种法" if original else "新建自种法",
                         "保存种植法", advanced=True, base=base, crop_draft=crop,
                         trial_draft=crop_facts.get("trial") if crop_facts else None)


@login_required
@require_POST
def favorite(request, key):
    version = version_for(request, key)
    Favorite.objects.get_or_create(user=request.user, protocol=version.protocol)
    messages.success(request, "已加入收藏。")
    return redirect("detail", key=key)


@login_required
def supplement(request, key, number):
    return supplement_form(request, version_for(request, key, number))


@login_required
def community_help_submit_experience(request, pk):
    help_request = get_object_or_404(
        CommunityHelpRequest.objects.select_related("trial__version__protocol__parent__protocol"),
        pk=pk, trial__author=request.user,
    )
    if help_request.contribution_id:
        return redirect("detail", key=help_request.contribution.supplement_id)
    if not help_request.is_resolved or not help_request.resolution_note:
        raise Http404
    trial_version = help_request.trial.version
    parent = trial_version.protocol.parent
    base = (parent if parent and parent.protocol.method_id != "supplement" and readable(parent, request.user)
            else trial_version)
    return supplement_form(request, base, help_request)


def supplement_form(request, base, help_request=None):
    if base.protocol.method_id == "supplement":
        raise Http404
    form = forms.SupplementForm(
        request.POST if request.method == "POST" else None, base=base,
        initial={"reason": help_request.resolution_note} if help_request else None,
    )
    if request.method == "POST" and form.is_valid():
        try:
            with transaction.atomic():
                if help_request:
                    help_request = CommunityHelpRequest.objects.select_for_update().get(pk=help_request.pk)
                    if help_request.contribution_id:
                        return redirect("detail", key=help_request.contribution.supplement_id)
                    if not help_request.is_resolved or not help_request.resolution_note:
                        raise ValidationError("请先将求助标记为已解决并保存解决经过。")
                item = submit_supplement(
                    base, request.user, form.cleaned_data["field"], form.cleaned_data["value"], form.cleaned_data["reason"],
                )
                if help_request:
                    help_request.contribution = item
                    help_request.save(update_fields=["contribution"])
                ledger_record(request.user, "contribution", "contribution", item.pk, note=f"v{base.number}")
            messages.success(request, "补充已提交，可在知识共创查看审核情况。")
            return redirect("detail", key=item.supplement_id)
        except ValidationError as error:
            form.add_error(None, error)
    title = "提交求助经验" if help_request else "提交补充"
    return form_response(request, form, title, "提交审核", base=base)


def knowledge_visuals(request):
    return render(request, "knowledge_visuals.html")


def knowledge_references(request):
    return render(request, "knowledge_references.html")


@staff_member_required
def dao_points(request):
    from django.contrib.auth import get_user_model
    from .models import ContributorLedger
    helper = get_user_model().objects.filter(username="laozhou-help").first()
    ledger = ContributorLedger.objects.filter(user=helper).order_by("-created")[:10] if helper else []
    total = sum(row.points for row in ledger)
    return render(request, "dao_points.html", {"helper": helper, "ledger": ledger, "total": total})


def community_garden(request):
    from .models import GrowingCycle, GrowingSite
    site = GrowingSite.objects.filter(pk=1).first()
    cycle = GrowingCycle.objects.select_related("site", "version__protocol__crop").first()
    return render(request, "community_garden.html", {"site": site, "cycle": cycle})


def knowledge_topic(request, slug):
    from .models import KnowledgeBlock
    block = get_object_or_404(KnowledgeBlock, slug=f"topic-{slug}", kind="topics")
    return render(request, "knowledge_topic.html", {"topic": block.payload, "topic_slug": slug})


def pest_guide(request):
    from .pest_content import PEST_GUIDE

    return render(request, "pest_guide.html", {"pest": PEST_GUIDE})


def knowledge(request):
    return render(request, "knowledge.html")


def learn(request):
    return render(request, "learn.html")


def community(request):
    from . import xjdao
    rows = Contribution.objects.none()
    if request.user.is_authenticated:
        rows = Contribution.objects.filter(author=request.user)
    if request.user.is_staff:
        rows = Contribution.objects.all()
    help_requests = CommunityHelpRequest.objects.select_related("trial__version__protocol__crop").order_by("-is_featured", "-created")
    from .models import DiaryEntry, GardenDiary
    diaries = GardenDiary.objects.select_related("crop").filter(visibility="public").order_by("-planted_on", "-pk")[:12]
    entries = DiaryEntry.objects.select_related("diary__crop").filter(
        publish=True, diary__visibility=GardenDiary.Visibility.PUBLIC).order_by("-occurred_on", "-pk")[:12]
    return render(request, "community.html", {
        "rows": rows.select_related("base", "supplement__crop").order_by("-created"),
        "help_requests": help_requests[:30],
        "diaries": diaries, "entries": entries,
        "xjdao_configured": xjdao.is_configured(),
        "xjdao_identity": getattr(request.user, "xjdao_identity", None),
    })


@login_required
def community_methods(request):
    from .models import CommunityMethod
    rows = CommunityMethod.objects.select_related("crop", "author").filter(visibility="public")
    if request.user.is_authenticated:
        own = CommunityMethod.objects.select_related("crop", "author").filter(author=request.user)
        rows = (rows | own).distinct()
    return render(request, "community_methods.html", {"methods": rows})


@login_required
def community_method_new(request):
    from .forms import CommunityMethodForm
    form = CommunityMethodForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        item = form.save(commit=False)
        item.author = request.user
        item.save()
        messages.success(request, "补充法已发布。")
        return redirect("community_method_detail", pk=item.pk)
    return render(request, "community_method_form.html", {"form": form, "title": "发布我的种植方法"})


def community_method_detail(request, pk):
    from .models import CommunityMethod
    item = get_object_or_404(CommunityMethod.objects.select_related("crop", "author"), pk=pk)
    if item.visibility == "private" and (not request.user.is_authenticated or request.user != item.author and not request.user.is_staff):
        raise Http404
    if item.visibility == "preview" and not request.user.is_authenticated:
        return redirect(f"/login/?next={request.path}")
    return render(request, "community_method_detail.html", {"item": item, "can_edit": request.user.is_authenticated and (request.user == item.author or request.user.is_staff)})


@login_required
def community_method_edit(request, pk):
    from .forms import CommunityMethodForm
    from .models import CommunityMethod
    item = get_object_or_404(CommunityMethod, pk=pk)
    if request.user != item.author and not request.user.is_staff:
        raise Http404
    form = CommunityMethodForm(request.POST or None, instance=item)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "补充法已更新。")
        return redirect("community_method_detail", pk=item.pk)
    return render(request, "community_method_form.html", {"form": form, "title": "编辑我的种植方法"})


@staff_member_required(login_url="/login/")
def review(request, pk):
    item = get_object_or_404(Contribution.objects.select_related("base__protocol", "author"), pk=pk)
    form = forms.ReviewForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        d = form.cleaned_data
        try:
            review_supplement(item, request.user, d["decision"] == "accept", d["note"], d["source"], d["locator"])
            messages.success(request, "审核记录已保存。")
            return redirect("community")
        except ValidationError as error:
            form.add_error(None, error)
    return form_response(request, form, "审核补充", "保存审核决定", contribution=item, base=item.base)


@login_required
def trial(request, key, number):
    version = version_for(request, key, number)
    if version.protocol.owner_id != request.user.pk or version.protocol.method_id != "personal":
        raise Http404
    try:
        cycle_key = int(request.GET.get("cycle", "0"))
    except ValueError:
        raise Http404 from None
    cycle = get_object_or_404(GrowingCycle, pk=cycle_key, site__owner=request.user,
                              version=version) if cycle_key else None
    form = forms.TrialForm(request.POST if request.method == "POST" else None, request.FILES or None,
                           initial={"date": timezone.localdate()})
    if request.method == "POST" and form.is_valid():
        record = form.save(commit=False)
        if record.date > timezone.localdate() or (cycle and (
            record.date < cycle.started_on or (cycle.ended_on and record.date > cycle.ended_on)
        )):
            form.add_error("date", "实践日期必须在本茬期间，且不能晚于今天。")
        else:
            record.version = version
            record.author = request.user
            record.cycle = cycle
            with transaction.atomic():
                record.save()
                if photo := form.cleaned_data["photo"]:
                    TrialPhoto.objects.create(trial=record, content=photo)
                ledger_record(request.user, "trial", "trial", record.pk, note=f"v{version.number}")
            if cycle:
                return redirect("growing_cycle", pk=cycle.pk)
            return redirect("version", key=key, number=number)
    return form_response(request, form, "记录种植实践", "保存实践记录", base=version)


@lru_cache(maxsize=1)
def troubleshooting_library():
    path = settings.BASE_DIR / "data" / "observation-troubleshooting.json"
    return json.loads(path.read_text(encoding="utf-8"))


def latest_worsening_detail(record):
    details = record.worsening_details.defer("photo")
    if record.worsened_at:
        details = details.filter(created__gte=record.worsened_at)
    return details.first()


@login_required
def trial_troubleshooting(request, pk):
    record = get_object_or_404(
        Trial.objects.select_related("version__protocol__crop"), pk=pk, author=request.user
    )
    detail = latest_worsening_detail(record)
    if record.follow_up == Trial.FollowUp.WORSENED and detail is None:
        return redirect("trial_worsening_detail", pk=record.pk)
    items = dict.fromkeys([*record.observation_items, *(detail.observation_items if detail else [])])
    library = troubleshooting_library()
    options = [option for item in items for option in library.get(item, [])]
    if not options:
        raise Http404
    choices = [(option["key"], option["title"]) for option in options]
    choices.append(("uncertain", "暂不确定"))
    form = django_forms.Form(request.POST if request.method == "POST" else None,
                             initial={"choice": record.troubleshooting_choice})
    form.fields["choice"] = django_forms.ChoiceField(
        label="最符合我观察到的情况", choices=choices, widget=django_forms.RadioSelect,
    )
    if request.method == "POST" and form.is_valid():
        record.troubleshooting_choice = form.cleaned_data["choice"]
        record.save(update_fields=["troubleshooting_choice"])
        messages.success(request, "已保存你的判断。")
        return redirect("trial_troubleshooting", pk=record.pk)
    return render(request, "trial_troubleshooting.html", {
        "record": record, "options": options, "form": form, "worsening_detail": detail,
    })


@login_required
def trial_next_observation(request, pk):
    record = get_object_or_404(
        Trial.objects.select_related("version__protocol__crop"),
        pk=pk, author=request.user, troubleshooting_choice="uncertain",
    )
    detail = latest_worsening_detail(record)
    if record.follow_up == Trial.FollowUp.WORSENED and detail is None:
        return redirect("trial_worsening_detail", pk=pk)
    items = {*record.observation_items, *(detail.observation_items if detail else [])}
    checks = ["记下观察日期，尽量从相同角度拍一张整株照。"]
    if Trial.ObservationItem.WILTING in items:
        checks.append("摸一下表层下的盆土，记录偏干、微湿还是很湿；对比早晚叶片状态。")
    if Trial.ObservationItem.LEAF_DAMAGE in items:
        checks.append("对比旧照片，记录斑点或孔洞有没有变多，检查叶背有没有虫体。")
    checks.append("记下自上次以来做过的调整，以及变化集中在哪些叶片。")
    return render(request, "trial_next_observation.html", {"record": record, "checks": checks})


@login_required
def trial_help_create(request, pk):
    record = get_object_or_404(
        Trial.objects.select_related("version__protocol__crop"),
        pk=pk, author=request.user, troubleshooting_choice="uncertain",
    )
    existing = CommunityHelpRequest.objects.filter(trial=record).first()
    if existing:
        return redirect("community_help_detail", pk=existing.pk)
    if record.follow_up == Trial.FollowUp.WORSENED and latest_worsening_detail(record) is None:
        return redirect("trial_worsening_detail", pk=pk)
    form = forms.CommunityHelpForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        help_request, _ = CommunityHelpRequest.objects.get_or_create(
            trial=record, defaults={"question": form.cleaned_data["question"]},
        )
        return redirect("community_help_detail", pk=help_request.pk)
    return render(request, "community_help_form.html", {"record": record, "form": form})


def community_help_detail(request, pk):
    item = get_object_or_404(CommunityHelpRequest.objects.select_related("trial__version__protocol__crop"), pk=pk)
    if request.method == "POST" and not request.user.is_authenticated:
        return redirect("login")
    can_manage = request.user.is_authenticated and item.trial.author_id == request.user.pk
    resolving = request.method == "POST" and request.POST.get("action") == "resolution"
    if resolving and (not can_manage or not item.is_resolved):
        raise Http404
    resolution_form = forms.CommunityHelpResolutionForm(
        request.POST if resolving else None, initial={"resolution_note": item.resolution_note},
    )
    form = forms.CommunityHelpReplyForm(request.POST if request.method == "POST" and not resolving else None)
    if resolving and resolution_form.is_valid():
        note = resolution_form.cleaned_data["resolution_note"]
        CommunityHelpRequest.objects.filter(pk=pk, is_resolved=True).exclude(resolution_note=note).update(
            resolution_note=note, is_featured=False,
        )
        return redirect("community_help_detail", pk=pk)
    if request.method == "POST" and not resolving and form.is_valid():
        CommunityHelpReply.objects.create(help_request=item, author=request.user, message=form.cleaned_data["message"])
        return redirect("community_help_detail", pk=pk)
    from django.db.models import Sum
    from .models import ContributorLedger
    replies = list(item.replies.select_related("author"))
    reply_ids = [str(reply.pk) for reply in replies]
    reply_points = dict(ContributorLedger.objects.filter(
        target_kind="community_reply", target_id__in=reply_ids).values_list("target_id", "points"))
    for reply in replies:
        reply.points = reply_points.get(str(reply.pk), 0)
    helper_totals = {str(row["user_id"]): row["total"] for row in ContributorLedger.objects.filter(
        user_id__in=item.replies.values_list("author_id", flat=True)).values("user_id").annotate(total=Sum("points"))}
    xjdao_text = f"【知耕 OpenGrow · 社区求助】{item.trial.version.protocol.crop}：{item.question[:180]}"
    xjdao_article_url = request.build_absolute_uri() if request.get_host() else ""
    return render(request, "community_help_detail.html", {
        "item": item, "replies": replies, "form": form, "can_manage": can_manage, "resolution_form": resolution_form,
        "reply_points": reply_points, "helper_totals": helper_totals,
        "xjdao_text": xjdao_text, "xjdao_article_url": xjdao_article_url,
    })


@login_required
@require_POST
def community_help_resolve(request, pk):
    item = get_object_or_404(CommunityHelpRequest, pk=pk, trial__author=request.user)
    state = request.POST.get("state")
    if state not in ("resolved", "open"):
        return HttpResponse("请选择有效的求助状态。", status=400)
    if state == "resolved":
        CommunityHelpRequest.objects.filter(pk=item.pk).update(is_resolved=True)
    else:
        CommunityHelpRequest.objects.filter(pk=item.pk).update(is_resolved=False, is_featured=False)
    return redirect("community_help_detail", pk=pk)


@staff_member_required(login_url="/login/")
@require_POST
def community_help_feature(request, pk):
    item = get_object_or_404(CommunityHelpRequest, pk=pk)
    state = request.POST.get("state")
    if state == "unfeatured":
        CommunityHelpRequest.objects.filter(pk=item.pk).update(is_featured=False)
    elif state == "featured":
        updated = CommunityHelpRequest.objects.filter(
            pk=item.pk, is_resolved=True, contribution__isnull=False,
        ).exclude(resolution_note="").update(is_featured=True)
        if not updated:
            messages.error(request, "精选需要已解决且由求助者提交的经验。")
    else:
        return HttpResponse("请选择有效的精选状态。", status=400)
    return redirect("community_help_detail", pk=pk)


@login_required
@require_POST
def community_help_reply_helpful(request, pk):
    reply = get_object_or_404(CommunityHelpReply, pk=pk, help_request__trial__author=request.user)
    state = request.POST.get("state")
    if state not in ("helpful", "unmarked"):
        return HttpResponse("请选择有效的回复标记。", status=400)
    reply.is_helpful = state == "helpful"
    reply.save(update_fields=["is_helpful"])
    return redirect("community_help_detail", pk=reply.help_request_id)



@login_required
@require_POST
@transaction.atomic
def trial_follow_up(request, pk):
    record = get_object_or_404(
        Trial.objects.select_related("version").select_for_update(of=("self",)).exclude(troubleshooting_choice=""),
        pk=pk, author=request.user,
    )
    follow_up = request.POST.get("follow_up")
    if follow_up not in Trial.FollowUp.values:
        return HttpResponse("请选择好转、没变化或变严重。", status=400)
    if follow_up == Trial.FollowUp.WORSENED and record.follow_up != follow_up:
        record.worsened_at = timezone.now()
    record.follow_up = follow_up
    record.save(update_fields=["follow_up", "worsened_at"])
    if follow_up == Trial.FollowUp.WORSENED:
        return redirect("trial_worsening_detail", pk=record.pk)
    messages.success(request, "已更新原观察记录。")
    if record.cycle_id:
        return redirect("growing_cycle", pk=record.cycle_id)
    return redirect("version", key=record.version.protocol_id, number=record.version.number)


@login_required
@transaction.atomic
def trial_worsening_detail(request, pk):
    record = get_object_or_404(
        Trial.objects.select_for_update(), pk=pk, author=request.user, follow_up=Trial.FollowUp.WORSENED,
    )
    if latest_worsening_detail(record):
        return redirect("trial_troubleshooting", pk=record.pk)
    form = forms.WorseningDetailForm(
        request.POST if request.method == "POST" else None, request.FILES or None,
    )
    if request.method == "POST" and form.is_valid():
        values = form.cleaned_data
        record.worsening_details.create(
            observation_items=values["observation_items"], notes=values["notes"],
            photo=values["photo"] or b"", has_photo=bool(values["photo"]),
        )
        messages.success(request, "已补充到原观察，可以重新排查。")
        return redirect("trial_troubleshooting", pk=record.pk)
    return form_response(request, form, "补充变严重后的情况", "保存并重新排查")


@login_required
@require_safe
def trial_worsening_photo(request, pk):
    detail = get_object_or_404(TrialWorseningDetail, pk=pk, trial__author=request.user, has_photo=True)
    return private_observation_photo(detail.photo)


def private_observation_photo(content):
    response = HttpResponse(bytes(content), content_type="image/jpeg")
    response["Cache-Control"] = "private, no-store"
    return response


@login_required
@require_safe
def trial_photo(request, pk):
    photo = get_object_or_404(TrialPhoto, pk=pk, trial__author=request.user)
    return private_observation_photo(photo.content)


def export(request, key, number, kind):
    version = version_for(request, key, number)
    if kind not in {"json", "csv", "md"}:
        raise Http404
    evidence = [{"source_id": item.source_id, "field": item.field, "locator": item.locator, "note": item.note}
                for item in version.evidence.all()]
    document = document_for_use(version)
    data = {"type": "protocol", "ogp": document, "evidence": evidence}
    if kind == "json":
        body = json.dumps(document, ensure_ascii=False, indent=2)
        mime = "application/json"
    elif kind == "md":
        body = "---\n" + yaml.safe_dump(data, allow_unicode=True, sort_keys=False) + "---\n\n# " + version.document["protocol_title"] + "\n"
        mime = "text/markdown"
    else:
        output = io.StringIO()
        writer = csv.DictWriter(output, fieldnames=["type", "ogp", "evidence"])
        writer.writeheader()
        writer.writerow({**data, "ogp": json.dumps(data["ogp"], ensure_ascii=False),
                         "evidence": json.dumps(evidence, ensure_ascii=False)})
        body, mime = output.getvalue(), "text/csv"
    response = HttpResponse(body, content_type=f"{mime}; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="ogp-{key}-v{number}.{kind}"'
    return response


@staff_member_required(login_url="/login/")
def intake(request):
    form = forms.IntakeForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        file = form.cleaned_data["file"]
        try:
            item = register_document(form.cleaned_data["source"], file.name, file.read(MAX_BYTES + 1))
            return redirect("intake_item", pk=item.pk)
        except ValidationError as error:
            form.add_error(None, error)
    return render(request, "intake.html", {"form": form, "records": Intake.objects.select_related("source").order_by("-created")})


@staff_member_required(login_url="/login/")
def intake_item(request, pk):
    item = get_object_or_404(Intake.objects.select_related("source"), pk=pk)
    if request.method == "POST":
        item = parse_document(item.pk)
        return redirect("intake_item", pk=item.pk)
    return render(request, "intake_item.html", {"item": item})


@staff_member_required(login_url="/login/")
def structured(request, key=None, number=None):
    base = version_for(request, key, number) if key else None
    if base and (base.protocol.method_id != "scientific"
                 or base.protocol.visibility == "public"):
        raise Http404
    intake_id = request.GET.get("intake", "")
    intake_record = get_object_or_404(Intake, pk=intake_id) if intake_id.isdecimal() else None
    initial = {"document": empty_document(), "evidence": []}
    if base:
        d = base.document
        initial = {"title": d["protocol_title"], "crop": d["crop_id"], "method": d["method_type"],
                   "document": {key: d[key] for key in empty_document()}, "evidence": [
                    {"source_id": item.source_id, "field": item.field, "locator": item.locator, "note": item.note}
                    for item in base.evidence.all()]}
    form = forms.StructuredForm(request.POST or None, initial=initial)
    for field in ("crop", "method"):
        form.fields[field].disabled = bool(base)
    if request.method == "POST" and form.is_valid():
        d = form.cleaned_data
        try:
            with transaction.atomic():
                if not isinstance(d["document"], dict) or set(d["document"]) - set(empty_document()):
                    raise ValidationError("结构化内容应以表单初始 OGP 对象为模板。")
                doc = empty_document()
                for key, value in d["document"].items():
                    if isinstance(doc[key], dict):
                        if not isinstance(value, dict):
                            raise ValidationError(f"{key} 应为对象。")
                        doc[key].update(value)
                    else:
                        doc[key] = value
                doc.update(protocol_title=d["title"])
                doc["verification"].update(review_status="approved" if d["publish"] else "pending",
                    verification_status="unverified", evidence_type=d["evidence"][0][0].kind,
                    reviewer=str(request.user.pk) if d["publish"] else None, field_trial_records=None)
                if d["publish"]:
                    if not request.user.has_perm("opengrow.publish_protocol"):
                        raise ValidationError("发布需要农业专业审核权限。")
                    source_fields = {field for source, field, _, _ in d["evidence"] if source.access == "public"
                                     and source.standard_status not in {"withdrawn", "superseded"}}
                    stated_fields = {f"{group}.{field}" for group in EDITABLE[:-1] for field, value
                                     in doc[group].items() if value is not None and field not in {"latitude", "longitude"}}
                    if doc["steps"]:
                        stated_fields.add("steps")
                    if stated_fields - source_fields:
                        raise ValidationError("发布前补齐公开来源与定位：" + "、".join(sorted(stated_fields - source_fields)))
                visibility = "public" if d["publish"] else base.protocol.visibility if base else "private"
                if base:
                    protocol = Protocol.objects.select_for_update().get(pk=base.protocol_id)
                    protocol.visibility = visibility
                    protocol.save(update_fields=["visibility"])
                else:
                    protocol = Protocol.objects.create(crop=d["crop"], method=d["method"], owner=request.user,
                                                       visibility=visibility)
                if visibility != "private" and any(source.access == "restricted" for source, *_ in d["evidence"]):
                    raise ValidationError("公开内容不能关联授权受限证据。")
                result = save_version(protocol, doc, request.user, expected=base.pk if base else None,
                                      evidence=d["evidence"], change="专业审核发布" if d["publish"] else "结构化录入")
            return redirect("version", key=protocol.pk, number=result.number)
        except ValidationError as error:
            form.add_error(None, error)
    return form_response(request, form, "审核与修订协议" if base else "录入结构化种植协议", "保存协议",
                         base=base, intake_record=intake_record)

