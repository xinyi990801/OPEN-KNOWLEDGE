from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import Exists, OuterRef
from django.http import Http404, HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from .discovery import protocols_for_site
from . import weather
from .models import (CompostApplication, CompostBatch, Crop, GrowingCycle, GrowingOperation, GrowingSite, SoilRecord,
                     TrialPhoto, Version)
from .protocols import can_copy
from .views import form_response, public_latest

DATE = forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"})


class SiteForm(forms.ModelForm):
    class Meta:
        model = GrowingSite
        fields = ["kind", "name", "province", "city", "county", "direct_sun_hours", "area_m2", "has_rain_shelter", "notes"]
        labels = {"kind": "种植场景", "name": "地点名称", "province": "省级地区", "city": "城市",
                  "county": "区县", "direct_sun_hours": "每日直射光（小时）", "area_m2": "可用面积（平方米）",
                  "has_rain_shelter": "能否避雨", "notes": "种植条件"}
        help_texts = {"province": "如浙江省、河北省、北京市。", "notes": "可记录土壤、排水、种植环境和条件。无需填写详细地址。"}
        widgets = {"notes": forms.Textarea(attrs={"rows": 3})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # 面向阳台园艺与家庭小院，隐藏"农场"场景选项（数据保留，仅隐藏入口）
        self.fields["kind"].choices = [("balcony", "阳台与家庭小院")]
        self.fields["kind"].initial = "balcony"
        self.fields["kind"].label = "种植场景"


class SoilRecordForm(forms.ModelForm):
    class Meta:
        model = SoilRecord
        fields = ["kind", "recorded_on", "source_or_material", "amount_and_unit", "details"]
        labels = {
            "kind": "记录类型", "recorded_on": "采样或养护日期", "source_or_material": "检测机构或养护材料",
            "amount_and_unit": "养护用量与单位（选填）", "details": "检测结果或养护经过",
        }
        help_texts = {
            "source_or_material": "检测可填机构和报告编号；养护可填腐熟堆肥、有机肥等材料。",
            "details": "检测请按报告写项目、数值、单位和建议；养护请记下做了什么、处理了哪里、打算何时复查。",
        }
        widgets = {"recorded_on": forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}),
                   "details": forms.Textarea(attrs={"rows": 4})}

    def clean_recorded_on(self):
        value = self.cleaned_data["recorded_on"]
        if value > timezone.localdate():
            raise forms.ValidationError("实际记录日期不能晚于今天。")
        return value


class CyclePlanForm(forms.Form):
    version = forms.ModelChoiceField(label="本茬采用的种植方案版本", queryset=Version.objects.none())
    started_on = forms.DateField(label="开始日期", widget=DATE)

    def __init__(self, *args, owner, **kwargs):
        super().__init__(*args, **kwargs)
        from django.db.models import Q
        self.fields["version"].queryset = Version.objects.filter(
            Q(protocol__owner=owner, protocol__method_id="personal") |
            Q(protocol__visibility__in=["public", "preview"])
        ).select_related("protocol__crop").order_by("protocol__crop_id", "protocol_id", "-number")
        self.fields["version"].label_from_instance = lambda row: str(row)


class CycleSoilForm(forms.Form):
    pretreatment = forms.MultipleChoiceField(
        label="土壤前置处理（可多选）", choices=GrowingCycle.SOIL_PRETREATMENT_CHOICES,
        required=False, widget=forms.CheckboxSelectMultiple,
        help_text="播种/定植前做过哪些处理；不确定的可跳过，之后在周期记录里补。",
    )
    pretreatment_on = forms.DateField(label="前置处理日期", required=False, widget=DATE)
    pretreatment_notes = forms.CharField(
        label="前置处理说明", required=False, widget=forms.Textarea(attrs={"rows": 3}),
        help_text="记录材料、用量、处理时长或观察到的问题。",
    )
    compost_batch = forms.ModelChoiceField(
        label="使用已有堆肥批次（可选）", queryset=CompostBatch.objects.none(), required=False,
        empty_label="这次不用堆肥 / 稍后记录",
        help_text="选择后会在本茬自动生成一条「堆肥或土壤管理」农事记录。",
    )
    compost_amount_kg = forms.DecimalField(label="堆肥用量（kg）", required=False, min_value=0, decimal_places=2)
    compost_area_m2 = forms.DecimalField(label="施用面积（㎡）", required=False, min_value=0, decimal_places=2)

    def __init__(self, *args, owner, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["compost_batch"].queryset = CompostBatch.objects.filter(
            owner=owner).exclude(status=CompostBatch.Status.FAILED).select_related("site").order_by("-started_on")

    def clean(self):
        values = super().clean()
        if values.get("compost_batch") and not values.get("compost_amount_kg"):
            raise forms.ValidationError("选择了堆肥批次，请填写实际用量。")
        if values.get("compost_amount_kg") and not values.get("compost_batch"):
            raise forms.ValidationError("填写了堆肥用量，请选择对应的堆肥批次。")
        return values


class OperationForm(forms.ModelForm):
    class Meta:
        model = GrowingOperation
        fields = ["practice", "occurred_on", "target", "input_name", "registration_code", "amount_and_unit",
                  "earliest_harvest_on", "source", "observation"]
        labels = {"practice": "农事类型", "occurred_on": "实际作业日期", "target": "目的或病虫对象",
                  "input_name": "材料或产品名称", "registration_code": "农药登记号",
                  "amount_and_unit": "实际用量与单位", "earliest_harvest_on": "按标签确认的最早采收日",
                  "source": "引用资料", "observation": "操作与复查观察"}
        widgets = {"occurred_on": DATE, "earliest_harvest_on": DATE, "observation": forms.Textarea(attrs={"rows": 4})}

    def __init__(self, *args, cycle, **kwargs):
        super().__init__(*args, **kwargs)
        self.cycle = cycle

    def clean(self):
        data = super().clean()
        when = data.get("occurred_on")
        if when and (when < self.cycle.started_on or when > timezone.localdate() or
                     (self.cycle.ended_on and when > self.cycle.ended_on)):
            self.add_error("occurred_on", "实际作业要发生在本茬开始以后、结束以前，且不能晚于今天。")
        until = data.get("earliest_harvest_on")
        if until and when and until < when:
            self.add_error("earliest_harvest_on", "最早采收日不能早于作业日期。")
        if data.get("practice") == GrowingOperation.Practice.CHEMICAL:
            for key in ("input_name", "registration_code", "earliest_harvest_on"):
                if not data.get(key):
                    self.add_error(key, "化学防治请按实际产品标签填写这一项。")
        return data


def directory(request):
    demo_site = GrowingSite.objects.filter(owner__username="demo").first()
    return render(request, "growing_directory.html", {"demo_site": demo_site})


def _site_viewable(site, user):
    return bool(site.owner_id == user.pk or user.is_staff or site.owner.username == "demo")


@login_required
def sites(request):
    rows = (GrowingSite.objects.all() if request.user.is_staff else GrowingSite.objects.filter(owner=request.user)).order_by("kind", "name")
    demo_sites = GrowingSite.objects.filter(owner__username="demo").exclude(owner=request.user).order_by("kind", "name")
    return render(request, "growing_sites.html", {"sites": rows, "demo_sites": demo_sites})


@login_required
def site_edit(request, pk=None):
    site = get_object_or_404(GrowingSite, pk=pk, owner=request.user) if pk else GrowingSite(owner=request.user)
    kind = request.GET.get("kind", "")
    initial = {"kind": GrowingSite.Kind.BALCONY} if not pk else {}
    if not pk and kind == GrowingSite.Kind.BALCONY:
        from .balcony import CITY_PROVINCE
        city = request.GET.get("city", "")
        if city in CITY_PROVINCE:
            initial.update(province=CITY_PROVINCE[city], city=city)
        # Map selection can carry province/city/county/region_code explicitly.
        for field in ("province", "city", "county", "region_code"):
            value = request.GET.get(field, "").strip()
            if value:
                initial[field] = value
    form = SiteForm(request.POST or None, instance=site, initial=initial)
    if not pk:
        form.fields["kind"].choices = [(GrowingSite.Kind.BALCONY, "阳台／小院")]
    if request.method == "POST" and form.is_valid():
        return redirect("growing_site", pk=form.save().pk)
    return form_response(request, form, "编辑种植地点" if pk else "新建种植地点", "保存地点")


@login_required
def site_detail(request, pk):
    site = get_object_or_404(GrowingSite.objects.select_related("owner"), pk=pk)
    if not _site_viewable(site, request.user):
        raise Http404
    can_edit = site.owner_id == request.user.pk or request.user.is_staff
    weather_data = weather.weather_for(site.province, site.city)
    cycles = site.cycles.select_related("version__protocol__crop").order_by("-started_on", "-pk")
    crop_id = request.GET.get("crop", "")
    results = []
    if crop_id:
        get_object_or_404(Crop, pk=crop_id)
        candidates = protocols_for_site(public_latest().filter(protocol__crop_id=crop_id), site)
        results = [(version, can_copy(version) and version.protocol.method_id != "supplement")
                   for version in candidates]
    soil_records = site.soil_records.all() if site.kind == GrowingSite.Kind.FARM else ()
    return render(request, "growing_site.html", {
        "site": site, "cycles": cycles, "results": results, "soil_records": soil_records,
        "crop_id": crop_id, "crops": Crop.objects.order_by("name"), "weather": weather_data,
        "weather_city": site.city or site.province, "can_edit": can_edit,
    })


@login_required
def soil_record_create(request, site_id):
    site = get_object_or_404(GrowingSite, pk=site_id, owner=request.user, kind=GrowingSite.Kind.FARM)
    initial = {"recorded_on": timezone.localdate()}
    kind = request.GET.get("kind")
    if kind in SoilRecord.Kind.values:
        initial["kind"] = kind
    form = SoilRecordForm(request.POST if request.method == "POST" else None, initial=initial)
    if request.method == "POST" and form.is_valid():
        record = form.save(commit=False)
        record.site = site
        record.save()
        return redirect("growing_site", pk=site.pk)
    return form_response(request, form, "记录土壤检测或养护", "保存土壤记录")


def _wizard_key(site):
    return f"cycle-wizard:{site.pk}"


@login_required
def cycle_create(request, site_id):
    site = get_object_or_404(GrowingSite, pk=site_id, owner=request.user)
    key = _wizard_key(site)
    data = request.session.get(key) or {}
    initial = {"started_on": data.get("started_on") or timezone.localdate()}
    if request.GET.get("version"):
        initial["version"] = request.GET["version"]
    elif data.get("version"):
        initial["version"] = data["version"]
    form = CyclePlanForm(request.POST or None, owner=request.user, initial=initial)
    if request.method == "POST" and form.is_valid():
        request.session[key] = {
            **data,
            "version": str(form.cleaned_data["version"].pk),
            "started_on": form.cleaned_data["started_on"].isoformat(),
        }
        return redirect("growing_cycle_soil", site_id=site.pk)
    return render(request, "cycle_start_plan.html", {"site": site, "form": form, "step": 1})


@login_required
def cycle_soil(request, site_id):
    site = get_object_or_404(GrowingSite, pk=site_id, owner=request.user)
    key = _wizard_key(site)
    data = request.session.get(key) or {}
    if not data.get("version"):
        messages.info(request, "先选择种植方案，再填写土壤前置处理。")
        return redirect("growing_cycle_new", site_id=site.pk)
    initial = {
        "pretreatment": data.get("pretreatment", []),
        "pretreatment_on": data.get("pretreatment_on") or None,
        "pretreatment_notes": data.get("pretreatment_notes", ""),
        "compost_batch": data.get("compost_batch") or None,
        "compost_amount_kg": data.get("compost_amount_kg") or None,
        "compost_area_m2": data.get("compost_area_m2") or None,
    }
    form = CycleSoilForm(request.POST or None, owner=request.user, initial=initial)
    if request.method == "POST" and form.is_valid():
        values = form.cleaned_data
        request.session[key] = {
            **data,
            "pretreatment": values.get("pretreatment") or [],
            "pretreatment_on": values["pretreatment_on"].isoformat() if values.get("pretreatment_on") else None,
            "pretreatment_notes": values.get("pretreatment_notes") or "",
            "compost_batch": str(values["compost_batch"].pk) if values.get("compost_batch") else None,
            "compost_amount_kg": str(values["compost_amount_kg"]) if values.get("compost_amount_kg") else None,
            "compost_area_m2": str(values["compost_area_m2"]) if values.get("compost_area_m2") else None,
        }
        return redirect("growing_cycle_confirm", site_id=site.pk)
    return render(request, "cycle_start_soil.html", {"site": site, "form": form, "step": 2})


@login_required
def cycle_confirm(request, site_id):
    from datetime import date
    from decimal import Decimal
    site = get_object_or_404(GrowingSite, pk=site_id, owner=request.user)
    key = _wizard_key(site)
    data = request.session.get(key) or {}
    if not data.get("version"):
        return redirect("growing_cycle_new", site_id=site.pk)
    version = get_object_or_404(Version.objects.select_related("protocol__crop"), pk=data["version"])
    protocol = version.protocol
    if protocol.visibility not in ("public", "preview") and protocol.owner_id != request.user.pk:
        messages.error(request, "这个种植方案当前不可用，请重新选择。")
        return redirect("growing_cycle_new", site_id=site.pk)
    batch = None
    if data.get("compost_batch"):
        batch = get_object_or_404(CompostBatch, pk=data["compost_batch"], owner=request.user)
    if request.method == "POST":
        with transaction.atomic():
            cycle = GrowingCycle.objects.create(
                site=site, version=version, started_on=date.fromisoformat(data["started_on"]),
                soil_pretreatment=data.get("pretreatment") or [],
                soil_pretreatment_on=date.fromisoformat(data["pretreatment_on"]) if data.get("pretreatment_on") else None,
                soil_pretreatment_notes=data.get("pretreatment_notes") or "",
            )
            if batch:
                amount = Decimal(data.get("compost_amount_kg") or "0")
                application = CompostApplication.objects.create(
                    batch=batch, site=site, cycle=cycle,
                    applied_on=cycle.soil_pretreatment_on or cycle.started_on,
                    amount_kg=amount,
                    area_m2=Decimal(data["compost_area_m2"]) if data.get("compost_area_m2") else None,
                    notes="开始一茬时登记",
                )
                operation = GrowingOperation.objects.create(
                    cycle=cycle, practice=GrowingOperation.Practice.COMPOST,
                    occurred_on=application.applied_on, target=protocol.crop.name,
                    input_name=f"堆肥批次 #{batch.pk} · {batch.get_method_display()}",
                    amount_and_unit=f"{amount} kg",
                    observation="开始一茬时登记的土壤前置处理。",
                )
                application.operation = operation
                application.save(update_fields=["operation"])
        request.session.pop(key, None)
        messages.success(request, "本茬已开始，土壤前置处理与堆肥使用已记入周期。")
        return redirect("growing_cycle", pk=cycle.pk)
    labels = dict(GrowingCycle.SOIL_PRETREATMENT_CHOICES)
    summary = {
        "version": version, "started_on": date.fromisoformat(data["started_on"]),
        "pretreatment": [labels.get(key, key) for key in (data.get("pretreatment") or [])],
        "pretreatment_on": date.fromisoformat(data["pretreatment_on"]) if data.get("pretreatment_on") else None,
        "notes": data.get("pretreatment_notes") or "",
        "batch": batch, "amount": data.get("compost_amount_kg"), "area": data.get("compost_area_m2"),
    }
    return render(request, "cycle_start_confirm.html", {"site": site, "summary": summary, "step": 3})


def owned_cycle(request, pk):
    cycle = get_object_or_404(GrowingCycle.objects.select_related("site__owner", "site", "version__protocol__crop"), pk=pk)
    if not _site_viewable(cycle.site, request.user):
        raise Http404
    return cycle


@login_required
def cycle_detail(request, pk):
    cycle = owned_cycle(request, pk)
    can_edit = cycle.site.owner_id == request.user.pk or request.user.is_staff
    records = cycle.trials.filter(author=request.user).annotate(has_photo=Exists(TrialPhoto.objects.filter(
        trial_id=OuterRef("pk")))).prefetch_related("harvests__listing").order_by("-date")
    return render(request, "growing_cycle.html", {"cycle": cycle, "records": records, "can_edit": can_edit,
        "operations": cycle.operations.select_related("source").order_by("-occurred_on", "-pk")})


@login_required
def operation_create(request, pk):
    cycle = owned_cycle(request, pk)
    form = OperationForm(request.POST or None, initial={"occurred_on": timezone.localdate()}, cycle=cycle)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            locked = GrowingCycle.objects.select_for_update().get(pk=cycle.pk)
            when = form.cleaned_data["occurred_on"]
            if locked.ended_on and when > locked.ended_on:
                form.add_error("occurred_on", "种植周期已经结束。")
            else:
                operation = form.save(commit=False)
                operation.cycle = locked
                operation.save()
                return redirect("growing_cycle", pk=cycle.pk)
    return form_response(request, form, "记录实际农事", "保存农事", base=cycle.version)


@login_required
@require_POST
def cycle_close(request, pk):
    cycle = owned_cycle(request, pk)
    today = timezone.localdate()
    if cycle.started_on > today:
        return HttpResponseBadRequest("这个种植周期还没有开始。")
    if GrowingCycle.objects.filter(pk=cycle.pk, ended_on__isnull=True).update(ended_on=today):
        messages.success(request, "本茬已结束。仍可补录本茬期间发生的实际作业。")
    return redirect("growing_cycle", pk=cycle.pk)

