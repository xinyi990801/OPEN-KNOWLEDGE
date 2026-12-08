"""A light farm diary: planting date, homemade-fertilizer schedule, photo."""
from __future__ import annotations

from calendar import monthrange
from datetime import date, timedelta

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.dateparse import parse_date

from .forms import DiaryEntryForm, GardenDiaryForm
from .models import Crop, DiaryEntry, GardenDiary
from .plan_guides import guide_for


def _kind(title):
    if "播种" in title or "定植" in title:
        return "sow"
    if "追肥" in title or "松土" in title:
        return "feed"
    if "采收" in title:
        return "harvest"
    return "check"


def _schedule(crop, planted_on):
    guide = guide_for(crop)
    items = [
        (0, "播种 / 定植", "记下今天种了什么、几棵、用了多少堆肥。"),
        (7, "检查出苗 / 缓苗", "看叶片、土壤湿度；缺苗补种或间苗。"),
        (14, "第一次追肥", "优先用成熟堆肥浅覆盖或自制堆肥浸出液，少量试。"),
        (30, "第二次追肥 / 松土", "看长势决定是否补；不要盲目加量。"),
        (45, "病虫害检查", "拍叶背、嫩梢和盆土；先隔离异常盆。"),
    ]
    try:
        harvest_days = int(str(guide.get("days", "60")).split("–")[0])
    except (TypeError, ValueError):
        harvest_days = 60
    items.append((harvest_days, "预计采收", guide.get("care", "")))
    result = []
    for offset, title, detail in sorted(items):
        when = planted_on + timedelta(days=offset)
        result.append({"date": when, "offset": offset, "title": title, "detail": detail,
                       "kind": _kind(title)})
    return result


def _calendar(schedule):
    months = {}
    for item in schedule:
        months.setdefault((item["date"].year, item["date"].month), []).append(item)
    out = []
    for (year, month), items in sorted(months.items()):
        first = date(year, month, 1)
        lead = first.weekday()
        days = monthrange(year, month)[1]
        cells = [None] * lead
        by_day = {}
        for item in items:
            by_day.setdefault(item["date"].day, []).append(item)
        for day in range(1, days + 1):
            cells.append({"day": day, "date": date(year, month, day), "tasks": by_day.get(day, [])})
        while len(cells) % 7:
            cells.append(None)
        weeks = [cells[i:i + 7] for i in range(0, len(cells), 7)]
        out.append({"year": year, "month": month, "label": f"{year} 年 {month} 月", "weeks": weeks,
                    "tasks": items})
    return out


def _pick_calendar(months, requested, fallback):
    if not months:
        return None, None, None
    selected = None
    if requested:
        try:
            year, month = [int(part) for part in requested.split("-", 1)]
            selected = next((m for m in months if m["year"] == year and m["month"] == month), None)
        except (TypeError, ValueError):
            selected = None
    if not selected:
        selected = next((m for m in months if (m["year"], m["month"]) == (fallback.year, fallback.month)), months[0])
    idx = months.index(selected)
    prev_month = months[idx - 1] if idx > 0 else None
    next_month = months[idx + 1] if idx < len(months) - 1 else None
    return selected, prev_month, next_month


def _calendar_query(request, target):
    params = request.GET.copy()
    # A month change should not keep an old selected task/date record panel open.
    params.pop("date", None)
    params.pop("task", None)
    if target:
        year = target["year"] if isinstance(target, dict) else target.year
        month = target["month"] if isinstance(target, dict) else target.month
        params["cal"] = f"{year}-{month:02d}"
    else:
        params.pop("cal", None)
    return params.urlencode()


def _next_task(schedule, today):
    upcoming = [item for item in schedule if item["date"] >= today]
    if upcoming:
        return upcoming[0]
    return schedule[-1] if schedule else None


def _stored_plan(request, token):
    if not token:
        return {}
    snapshots = request.session.get("diary_plan_snapshots") or {}
    value = snapshots.get(token)
    return value if isinstance(value, dict) else {}


@login_required
def diary_new(request):
    crop = get_object_or_404(Crop, pk=(request.GET.get("crop") or request.POST.get("crop") or ""))
    plan_token = (request.GET.get("plan") or request.POST.get("plan") or "").strip()[:80]
    plan_snapshot = _stored_plan(request, plan_token)
    if plan_token and not plan_snapshot:
        messages.warning(request, "方案快照已过期或已被新方案替换；这一条日记仍可保存，但不会带当时的方案。")
    planted_on = request.GET.get("planted_on") or timezone.localdate().isoformat()
    initial = {"planted_on": planted_on}
    form = GardenDiaryForm(request.POST or None, request.FILES or None, initial=initial)
    if request.method == "POST" and form.is_valid():
        diary = form.save(commit=False)
        diary.owner = request.user
        diary.crop = crop
        diary.province = (request.POST.get("province") or "").strip()[:120]
        diary.city = (request.POST.get("city") or "").strip()[:120]
        diary.county = (request.POST.get("county") or "").strip()[:120]
        diary.region_code = (request.POST.get("region_code") or "").strip()[:16]
        diary.setup = (request.POST.get("setup") or "").strip()[:12]
        diary.scale = (request.POST.get("scale") or "").strip()[:12]
        diary.plan_snapshot = plan_snapshot
        photo = form.cleaned_data.get("photo")
        diary.photo = photo or b""
        diary.has_photo = bool(photo)
        diary.save()
        if plan_token:
            snapshots = dict(request.session.get("diary_plan_snapshots") or {})
            snapshots.pop(plan_token, None)
            request.session["diary_plan_snapshots"] = snapshots
        return redirect("diary_detail", pk=diary.pk)
    from urllib.parse import urlencode
    province = request.GET.get("province", "")
    city = request.GET.get("city", "")
    county = request.GET.get("county", "")
    region_code = request.GET.get("region_code", "")
    setup = request.GET.get("setup", "")
    scale = request.GET.get("scale", "")
    back_url = reverse("quick_plan") + "?" + urlencode(
        {k: v for k, v in {"crop": crop.pk, "province": province, "city": city, "county": county,
                           "region_code": region_code, "setup": setup, "scale": scale}.items() if v})
    from .models import DiaryEntry
    last_note = (DiaryEntry.objects.filter(diary__owner=request.user, diary__crop=crop)
                 .exclude(notes="").order_by("-created").values_list("notes", flat=True).first() or "")
    presets = [
        {"label": "播种/定植", "text": "今天播种/定植：____。天气：____。"},
        {"label": "浇水", "text": "今天浇水：土壤干湿____，浇到____。"},
        {"label": "追肥（堆肥）", "text": "今天追成熟堆肥：约____，方式____；没有用化肥。"},
        {"label": "检查虫害", "text": "今天检查：叶片____，发现____，处理____。"},
        {"label": "间苗/除草", "text": "今天间苗/除草：留____棵，拔掉____。"},
        {"label": "采收", "text": "今天采收：约____，从____部位采。"},
        {"label": "天气/温度", "text": "今天天气：____，温度____，对作物影响____。"},
    ]
    planted = form.initial.get("planted_on") or timezone.localdate().isoformat()
    schedule = _schedule(crop, timezone.localdate())
    cal_month, prev_cal, next_cal = _pick_calendar(_calendar(schedule), request.GET.get("cal"), timezone.localdate())
    return render(request, "diary_new.html", {
        "form": form, "crop": crop, "planted_on": planted,
        "schedule": schedule, "calendar_month": cal_month, "prev_cal": prev_cal, "next_cal": next_cal,
        "next_task": _next_task(schedule, timezone.localdate()), "today": timezone.localdate(),
        "prev_cal_query": _calendar_query(request, prev_cal), "next_cal_query": _calendar_query(request, next_cal),
        "province": request.GET.get("province", ""), "city": request.GET.get("city", ""),
        "county": request.GET.get("county", ""), "region_code": request.GET.get("region_code", ""),
        "setup": request.GET.get("setup", ""), "scale": request.GET.get("scale", ""),
        "note_presets": presets, "last_note": last_note,
        "plan_token": plan_token, "plan_snapshot": plan_snapshot,
        "back_url": back_url,
    })


def _can_view(diary, user):
    if diary.visibility == GardenDiary.Visibility.PUBLIC:
        return True
    if diary.visibility == GardenDiary.Visibility.PREVIEW:
        return user.is_authenticated
    return user.is_authenticated and (user == diary.owner or user.is_staff)


def diary_detail(request, pk):
    diary = get_object_or_404(GardenDiary.objects.select_related("crop", "owner"), pk=pk)
    if not _can_view(diary, request.user):
        raise Http404
    can_manage = request.user.is_authenticated and (request.user == diary.owner or request.user.is_staff)
    schedule = _schedule(diary.crop, diary.planted_on)
    today = timezone.localdate()
    try:
        selected_date = parse_date(request.GET.get("date", ""))
    except (TypeError, ValueError):
        selected_date = None
    selected_task = (request.GET.get("task") or "").strip()[:80]
    selected_entries = []
    if selected_date:
        entries = diary.entries.filter(occurred_on=selected_date, task_title=selected_task)
        if not can_manage:
            entries = entries.filter(publish=True)
        selected_entries = entries.order_by("created")
    cal_month, prev_cal, next_cal = _pick_calendar(_calendar(schedule), request.GET.get("cal"),
                                                    selected_date or today)
    return render(request, "diary_detail.html", {
        "diary": diary, "schedule": schedule, "calendar_month": cal_month,
        "prev_cal": prev_cal, "next_cal": next_cal,
        "next_task": _next_task(schedule, today), "today": today,
        "prev_cal_query": _calendar_query(request, prev_cal), "next_cal_query": _calendar_query(request, next_cal),
        "can_manage": can_manage,
        "entry_form": DiaryEntryForm(initial={"publish": bool(can_manage and diary.visibility == GardenDiary.Visibility.PUBLIC)}),
        "selected_date": selected_date, "selected_task": selected_task,
        "selected_entries": selected_entries,
    })


@login_required
def diary_entry_new(request, pk):
    diary = get_object_or_404(GardenDiary, pk=pk, owner=request.user)
    if request.method != "POST":
        return redirect("diary_detail", pk=pk)
    try:
        occurred_on = parse_date(request.POST.get("occurred_on", ""))
    except (TypeError, ValueError):
        occurred_on = None
    today = timezone.localdate()
    if not occurred_on:
        messages.error(request, "记录日期无效，请重新选择日历上的一天。")
        return redirect("diary_detail", pk=pk)
    if occurred_on > today:
        messages.error(request, "未来日期只是计划，不能当作已经发生的记录；请等实际做过再记。")
        return redirect(f"{reverse('diary_detail', args=[pk])}?date={occurred_on.isoformat()}")
    task_title = (request.POST.get("task_title") or "").strip()[:80]
    form = DiaryEntryForm(request.POST, request.FILES)
    if not form.is_valid():
        message = "记录未保存：" + "；".join(
            error for errors in form.errors.values() for error in errors)
        messages.error(request, message[:240])
        return redirect(f"{reverse('diary_detail', args=[pk])}?date={occurred_on.isoformat()}&task={task_title}")
    if form.is_valid():
        publish = bool(form.cleaned_data.get("publish", False)
                       and diary.visibility == GardenDiary.Visibility.PUBLIC)
        entry = DiaryEntry(diary=diary, occurred_on=occurred_on, task_title=task_title,
                           notes=form.cleaned_data.get("notes", ""), publish=publish)
        photo = form.cleaned_data.get("photo")
        entry.photo = photo or b""
        entry.has_photo = bool(photo)
        entry.save()
    return redirect(f"{reverse('diary_detail', args=[pk])}?date={occurred_on.isoformat()}&task={task_title}")


def diary_entry_photo(request, pk):
    entry = get_object_or_404(DiaryEntry.objects.select_related("diary"), pk=pk)
    if not entry.has_photo:
        raise Http404
    if not _can_view(entry.diary, request.user):
        raise Http404
    can_manage = request.user.is_authenticated and (
        request.user == entry.diary.owner or request.user.is_staff)
    if not entry.publish and not can_manage:
        raise Http404
    return HttpResponse(bytes(entry.photo), content_type="image/jpeg")


def diary_photo(request, pk):
    diary = get_object_or_404(GardenDiary, pk=pk)
    if not diary.has_photo or not _can_view(diary, request.user):
        raise Http404
    return HttpResponse(bytes(diary.photo), content_type="image/jpeg")
