"""Simplified first-run growing flow: place → crop → conditions → compost → plan."""
from __future__ import annotations

import re
import uuid
from urllib.parse import urlencode

from django.contrib import messages
from django.http import Http404
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone

from .balcony import (CITY_CLIMATE, CITY_PROVINCE, COMMON_FLOWERS, COMMON_VEGETABLES, GOALS,
                      NATIONAL_CITIES, city_climate, rank_crops)
from .compost_advice import POT_COUNT, SETUP_LABELS, recommend_setup, scale_options
from .compost_guides import METHODS as COMPOST_METHODS
from .compost_match import MATERIAL_GROUPS, method_choices
from .method_variants import find as find_variant, for_crop as variants_for
from .models import Crop
from .plan_guides import guide_for, tasks_for_stage
from . import yard
from .crop_visibility import is_visible, visible_qs
from . import analytics
from .models import AnalyticsEvent


def _valid_city(value):
    return value if value in CITY_CLIMATE else ""


def _find_crop(value):
    value = (value or "").strip()
    if not value:
        return None
    crop = Crop.objects.filter(pk=value).first()
    if crop and is_visible(crop.pk):
        return crop
    from .crop_catalogs import gardening_scope
    scope = gardening_scope()["crops"]
    crop = Crop.objects.filter(pk__in=scope, name=value).first()
    if crop:
        return crop
    for item in Crop.objects.filter(pk__in=scope):
        if value and value in (item.aliases or []):
            return item
    return None


def _variant_session_key(crop_key, variant_key):
    return f"method_custom:{crop_key}:{variant_key}"


def _back_to_method(request, crop, variant):
    fields = {key: request.GET.get(key, "") for key in (
        "city", "province", "county", "region_code", "setup", "scale", "sun", "scene")}
    fields.update({"crop": crop.pk if crop else "", "variant": ""})
    query = urlencode({key: value for key, value in fields.items() if value})
    return reverse("quick_plan") + ("?" + query if query else "")


def variant_edit(request):
    crop = _find_crop(request.GET.get("crop") or "")
    variant = find_variant(crop.pk, (request.GET.get("variant") or "").strip()) if crop else None
    if not crop or not variant:
        raise Http404
    session_key = _variant_session_key(crop.pk, variant["key"])
    back_url = _back_to_method(request, crop, variant)
    if request.method == "POST":
        if request.POST.get("reset"):
            request.session.pop(session_key, None)
            messages.success(request, "已恢复默认种法。")
            return redirect(back_url)
        months = []
        for token in re.split(r"[,，、\s]+", request.POST.get("months", "")):
            if token.isdigit() and 1 <= int(token) <= 12:
                months.append(int(token))
        months = sorted(set(months))
        steps = [line.strip() for line in request.POST.get("steps", "").splitlines() if line.strip()]
        custom = {
            "name": request.POST.get("name", "").strip()[:60],
            "container": request.POST.get("container", "").strip()[:300],
            "months": months,
            "days": request.POST.get("days", "").strip()[:30],
            "steps": steps[:12],
            "compost": request.POST.get("compost", "").strip()[:400],
            "risks": request.POST.get("risks", "").strip()[:400],
            "source_note": request.POST.get("source_note", "").strip()[:300],
        }
        if not custom["name"] or not custom["container"] or not months or not steps:
            messages.error(request, "名称、容器、月份和步骤不能空着。")
        else:
            request.session[session_key] = custom
            messages.success(request, "这套种法已经改成你的版本。")
            return redirect(back_url)
    current = {**variant, **request.session.get(session_key, {})}
    return render(request, "variant_edit.html", {
        "crop": crop, "variant": variant, "current": current,
        "months_text": "、".join(str(month) for month in current["months"]),
        "steps_text": "\n".join(current["steps"]),
        "custom": session_key in request.session, "back_url": back_url,
    })


def quick_plan(request):
    city = _valid_city((request.GET.get("city") or "").strip())
    province = (request.GET.get("province") or "").strip()[:80]
    county = (request.GET.get("county") or "").strip()[:80]
    region_code = (request.GET.get("region_code") or "").strip()[:16]
    if city:
        # Keep the province bound to the accepted climate city; never pair a
        # new map region with a city from another province.
        province = CITY_PROVINCE.get(city, province)
        request.session["quick_location"] = {
            "city": city, "province": province, "county": county, "region_code": region_code}
    elif province:
        # A map selection may resolve to a county without an internal climate
        # city. Use a city from the selected province, or ask for one; never
        # fall back to a stale city from a previous region.
        candidates = [item for item, item_province in CITY_PROVINCE.items()
                      if item_province == province and item in CITY_CLIMATE]
        if candidates:
            city = candidates[0]
            request.session["quick_location"] = {
                "city": city, "province": province, "county": county, "region_code": region_code}
        else:
            messages.info(request, "这个区县暂时没有内置气候参考城市，请选择附近城市。")
    else:
        saved = request.session.get("quick_location") or {}
        if _valid_city(str(saved.get("city") or "")):
            city = saved["city"]
            province = str(saved.get("province") or "")
            county = str(saved.get("county") or "")
            region_code = str(saved.get("region_code") or "")
    crop = _find_crop(request.GET.get("crop") or "")
    variant_key = (request.GET.get("variant") or "").strip()
    setup = request.GET.get("setup") or ""
    scale = request.GET.get("scale") or ""
    scale = scale if scale in POT_COUNT else ""
    sun = request.GET.get("sun") or "2"
    sun = sun if sun in ("0", "2", "6") else "2"
    month = timezone.localdate().month
    materials = request.GET.getlist("materials")
    compost_ok = request.GET.get("compost_ok") == "1"
    scene = request.GET.get("scene") or "balcony"
    scene = scene if scene in ("balcony", "yard") else "balcony"
    setup_choices = {"balcony": ("pot", "planter"), "yard": ("row1", "row2", "row3")}
    setup = setup if setup in setup_choices[scene] else ""
    chosen_key = request.GET.get("method") or ""
    chosen = COMPOST_METHODS.get(chosen_key) if chosen_key in COMPOST_METHODS else None

    variants = []
    for item in (variants_for(crop.pk) if crop else []):
        row = dict(item)
        custom = request.session.get(_variant_session_key(crop.pk, item["key"])) if crop else None
        if custom:
            row.update(custom)
            row["custom"] = True
            row["source_type"] = "用户修改"
            row["source_title"] = "基于原始种法修改"
            row["source_note"] = "月份、步骤或容器已被你改写，不再等同于原始来源。"
        variants.append(row)
    def _variant_matches(variant, selected_setup):
        return variant["scene"] == selected_setup or (
            selected_setup in ("row1", "row2", "row3") and variant["scene"] == "ground")

    matching_variants = [item for item in variants if setup and _variant_matches(item, setup)]
    variant = next((item for item in matching_variants if item["key"] == variant_key), None) if variant_key else None
    if not city:
        step = "city"
    elif not crop:
        step = "crop"
    elif not setup or not scale:
        step = "conditions"
    elif matching_variants and not variant:
        step = "method"
    elif not compost_ok and request.GET.get("skip") != "compost":
        step = "compost"
    else:
        step = "result"

    location = " · ".join(x for x in (province, county) if x) or city
    climate = city_climate(city, month) if city else None

    params = {}
    for key, value in (("city", city), ("province", province), ("county", county),
                       ("region_code", region_code), ("crop", crop.pk if crop else ""),
                       ("setup", setup), ("scale", scale), ("sun", sun),
                       ("scene", "" if scene == "balcony" else scene),
                       ("variant", variant["key"] if variant else "")):
        if value:
            params[key] = str(value)

    recommendations = []
    recommendation_groups = []
    yard_note = ""
    if step == "crop" and scene == "yard":
        yard_data = yard.summary(city, month)
        visible_items = [{**item, "in_season": month in (item.get("months") or [])}
                         for item in yard_data["items"] if is_visible(item.get("key", ""))]
        recommendation_groups = [{"label": "小院/社区推荐（室外）", "items": visible_items}]
        recommendations = visible_items
        yard_note = yard_data["note"]
    elif step == "crop":
        ranked, _, _ = rank_crops(city, month, int(sun), True, mode="easy", goals=set())
        from .views import production_index
        prod = production_index()
        flower_categories = {"草本花卉", "木本花卉", "藤本花卉", "观赏植物", "球根花卉",
                             "兰科花卉", "观叶及多肉", "观赏水生植物"}
        groups = {
            "vegetables": {"label": "最常见的 5 种菜", "items": []},
            "flowers": {"label": "最常见的 5 种花", "items": []},
        }
        for item in ranked:
            obj = Crop.objects.filter(pk=item["key"]).first()
            if obj and not is_visible(obj.pk):
                continue
            if not obj:
                continue
            if obj.pk in COMMON_VEGETABLES:
                bucket = "vegetables"
            elif obj.pk in COMMON_FLOWERS or obj.category in flower_categories:
                bucket = "flowers"
            else:
                continue
            if len(groups[bucket]["items"]) >= 5:
                continue
            g = guide_for(obj)
            method = next((label for key, label, _ in g["methods"] if key == g["recommend"]), "")
            how = (prod.get(obj.pk) or {}).get("planting") or g.get("care") or ""
            card = {"key": obj.pk, "name": obj.name, "category": obj.category,
                    "pot": g.get("potText", ""), "method": method, "how": how[:90],
                    "in_season": item["in_season"]}
            groups[bucket]["items"].append(card)
            if all(len(group["items"]) >= 5 for group in groups.values()):
                break
        recommendation_groups = list(groups.values())
        recommendations = [card for group in recommendation_groups for card in group["items"]]

    guide = guide_for(crop) if crop else None
    rec = recommend_setup(crop, "planning", scale, "new", setup or "pot") if crop and setup and scale else None
    compost_match = None
    compost_method_choices = []
    if step == "compost" and crop:
        from .compost_match import match
        space = "balcony" if setup == "pot" else ("small_yard" if setup == "planter" else "yard")
        compost_match = match(materials, space=space, time="1month", smell="low")
        if not chosen and compost_match.get("best"):
            chosen = COMPOST_METHODS.get(compost_match["best"]["key"])
            chosen_key = compost_match["best"]["key"]
        compost_method_choices = [c for c in method_choices(materials, setup, chosen_key)
                                  if c["key"] != "biofertilizer"]
    if chosen and rec:
        from .compost_recipe import for_method, visual_for
        recipe = for_method(chosen["key"], setup, scale)
        rec = dict(rec)
        rec["method_title"] = chosen["title"]
        rec["method_key"] = chosen["key"]
        rec["method"] = chosen
        rec["why"] = chosen.get("subtitle", "")
        rec["batch"] = recipe["batch"]
        rec["ratio"] = recipe["ratio"]
        rec["visual"] = visual_for(chosen["key"])
        rec["amount"] = recipe["batch"]
        rec["budget"] = chosen.get("cost", "")
        rec["usage"] = {"title": recipe["usage_title"], "steps": recipe["usage_steps"]}
    if rec:
        from .compost_recipe import for_method, visual_for
        recipe = for_method(rec.get("method_key", "box"), setup, scale)
        rec.setdefault("batch", recipe["batch"])
        rec.setdefault("ratio", recipe["ratio"])
        rec.setdefault("visual", visual_for(rec.get("method_key", "box")))
    pot = guide.get("pot", "standard") if guide else "standard"
    container_text = ""
    if variant:
        container_text = variant["container"]
    elif setup == "pot" and guide:
        container_text = guide.get("potText", "标准盆")
    elif setup == "planter":
        container_text = "种植槽：深 20–30cm，长度按 60–120cm 选；底部排水，确认阳台/小院承重。"
    elif setup in ("row1", "row2", "row3"):
        rows = {"row1": "一行", "row2": "两行", "row3": "三行"}[setup]
        container_text = f"{rows}地栽：先确认排水、前茬、板结和污染历史；行距按作物冠幅留 30–60cm，成熟堆肥翻入 10–20cm。"
    elif setup == "ground":
        container_text = "直接种地上/小院：先确认排水、前茬、板结和污染历史；成熟堆肥翻入 10–20cm。"
    if guide and not container_text:
        container_text = guide.get("potText", "标准盆")
    if step == "result":
        analytics.record(request, AnalyticsEvent.Kind.PLAN_GENERATED, crop_key=crop.pk if crop else "")
    from urllib.parse import urlencode
    site_query = urlencode({k: v for k, v in (("kind", "balcony"), ("province", province), ("city", city),
                                             ("county", county), ("region_code", region_code)) if v})
    save_url = reverse("growing_site_new") + "?" + site_query if site_query else reverse("growing_site_new")
    method_label = next((label for key, label, _ in guide["methods"] if key == guide["recommend"]), "") if guide else ""
    plan_token = ""
    plan_snapshot = {}
    if step == "result" and crop:
        plan_snapshot = {
            "variant": (variant or {}).get("name") or method_label or "",
            "variant_steps": [str(step)[:500] for step in ((variant or {}).get("steps") or [])[:12]],
            "container": container_text,
            "setup": setup,
            "scale": scale,
            "month": month,
            "compost": {
                "title": (rec or {}).get("method_title") or "",
                "ratio": (rec or {}).get("ratio") or "",
                "amount": (rec or {}).get("amount") or "",
            },
        }
        plan_token = uuid.uuid4().hex
        snapshots = dict(request.session.get("diary_plan_snapshots") or {})
        snapshots[plan_token] = plan_snapshot
        # Keep only the three most recent plans; no unbounded session growth.
        for stale in list(snapshots)[:-3]:
            snapshots.pop(stale, None)
        request.session["diary_plan_snapshots"] = snapshots
    diary_query = urlencode({k: v for k, v in (("crop", crop.pk if crop else ""), ("province", province),
                                              ("city", city), ("county", county), ("region_code", region_code),
                                              ("setup", setup), ("scale", scale), ("plan", plan_token)) if v})
    diary_url = reverse("diary_new") + "?" + diary_query if diary_query else reverse("diary_new")
    tasks = tasks_for_stage(guide, "planning") if guide else []
    skip_params = request.GET.copy()
    skip_params["skip"] = "compost"
    skip_compost_url = "?" + skip_params.urlencode()
    scene_params = request.GET.copy()
    scene_params.pop("scene", None)
    balcony_query = scene_params.urlencode()
    scene_params["scene"] = "yard"
    yard_query = scene_params.urlencode()

    return render(request, "quick_plan.html", {
        "step": step, "city": city, "province": province, "county": county, "cities": NATIONAL_CITIES,
        "location": location, "crop": crop, "setup": setup, "scale": scale, "sun": sun,
        "month": month, "params": params, "recommendations": recommendations,
        "scene": scene, "yard_note": yard_note,
        "scene_balcony_url": "?" + balcony_query if balcony_query else "?",
        "scene_yard_url": "?" + yard_query,
        "recommendation_groups": recommendation_groups,
        "variant": variant,
        "variant_options": sorted(matching_variants, key=lambda item: item["months"][0]),
        "variant_mismatch_count": max(0, len(variants) - len(matching_variants)),
        "skip_compost_url": skip_compost_url,
        "crop_choices": visible_qs(Crop.objects.order_by("name")), "guide": guide,
        "setup_labels": {key: SETUP_LABELS[key] for key in setup_choices[scene]},
        "scale_options": ([("1-2", "1–2 棵"), ("3", "3 棵"), ("3-5", "3–5 棵"),
                           ("6-10", "6–10 棵"), ("10+", "10 棵以上")]
                          if scene == "balcony" else
                          [("1-2", "少量（约 6 棵）"), ("3", "约 12 棵"), ("3-5", "约 20 棵"),
                           ("6-10", "约 30 棵"), ("10+", "更多")]),
        "scale": scale, "climate": climate, "rec": rec, "pot": pot,
        "method_label": method_label, "materials": materials, "material_groups": MATERIAL_GROUPS,
        "compost_match": compost_match, "compost_method_choices": compost_method_choices,
        "chosen": chosen, "chosen_key": chosen_key,
        "tasks": tasks, "goals": GOALS, "container_text": container_text, "save_url": save_url,
        "diary_url": diary_url,
    })
