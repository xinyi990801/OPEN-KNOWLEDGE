from django import forms
from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.http import Http404
from django.shortcuts import get_object_or_404, render
from django.utils import timezone

from .balcony import CITY_PROVINCE, NATIONAL_CITIES
from .crop_catalogs import gardening_scope
from .models import Crop, GrowingSite
from .views import garden_versions, public_latest


class DiscoveryForm(forms.Form):
    city = forms.ChoiceField(label="城市", required=False, choices=[("", "全部城市"), *NATIONAL_CITIES])
    crop = forms.ModelChoiceField(label="作物", required=False, queryset=Crop.objects.order_by("name"))
    variety = forms.CharField(label="品种编号", required=False, max_length=100)
    date = forms.DateField(label="计划日期", required=False, widget=forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}))
    scenario = forms.ChoiceField(label="栽培场景", required=False, choices=[
        ("", "全部场景"), ("balcony", "阳台"), ("greenhouse", "设施大棚"), ("open_field", "露地"),
    ])


VEGETABLE_CATEGORIES = (
    "叶菜类", "茄果类", "瓜类", "根茎薯芋类", "豆类", "甘蓝及花菜类", "葱蒜及香辛类",
)


class FarmStarterForm(DiscoveryForm):
    city = forms.ChoiceField(label="地块所在城市", choices=[("", "请选择城市"), *NATIONAL_CITIES])
    crop = forms.ModelChoiceField(
        label="想试种的蔬菜（选填）", required=False,
        queryset=Crop.objects.filter(category__in=VEGETABLE_CATEGORIES).order_by("name"),
        empty_label="帮我找蔬菜",
    )
    variety = None
    scenario = forms.ChoiceField(label="地块类型", choices=[
        ("", "请选择地块类型"), ("open_field", "露地"), ("greenhouse", "设施大棚"),
    ])



@login_required
def discover_for_site(request, site_id):
    site = get_object_or_404(GrowingSite, pk=site_id, owner=request.user, kind=GrowingSite.Kind.FARM)
    return discover(request, site=site)


def regional_match(field, name="", suffix=""):
    field_path = f"document__region__{field}"
    conditions = Q(**{f"{field_path}__isnull": True}) | Q(**{f"{field_path}__in": [""]})
    conditions |= Q(**{field_path: None})
    if name:
        alternatives = {name, name.removesuffix(suffix), name.removesuffix(suffix) + suffix}
        conditions |= Q(**{f"{field_path}__in": sorted(alternatives)})
    return conditions


def protocols_for_site(candidates, site):
    province = site.province.strip()
    province_names = {
        province, *(name for name in CITY_PROVINCE.values()
                    if name.removesuffix("省").removesuffix("市") == province),
    }
    candidates = candidates.filter(
        regional_match("city", site.city.strip(), "市"),
        regional_match("county", site.county.strip()),
        document__region__province__in=sorted(province_names),
    )
    if site.kind == GrowingSite.Kind.BALCONY:
        return candidates.filter(document__cultivation__balcony=True)
    return candidates.filter(
        Q(document__cultivation__open_field=True) | Q(document__cultivation__greenhouse=True)
    )


def discover(request, site=None):

    if site is None and request.GET.get("goal") == "farm-home":
        raise Http404
    farm_starter = site is not None
    by_crop = not farm_starter and request.GET.get("mode") == "crop"
    form_class = FarmStarterForm if farm_starter else DiscoveryForm
    submitted = request.GET if set(request.GET) - {"goal"} else None
    form = form_class(submitted, initial={"date": timezone.localdate()})
    if site:
        form.fields.pop("city")
    else:
        form.fields.pop("scenario")
        form.fields["crop"].queryset = form.fields["crop"].queryset.filter(pk__in=gardening_scope()["crops"])
    rows = []
    province = None
    values = {}
    if form.is_valid():
        values = form.cleaned_data
        candidates = public_latest() if farm_starter else garden_versions()
        if farm_starter:
            candidates = candidates.filter(protocol__crop__category__in=VEGETABLE_CATEGORIES)
        if site:
            province = site.province.strip()
            candidates = protocols_for_site(candidates, site)
        elif values.get("city"):
            province = CITY_PROVINCE[values["city"]]
            candidates = candidates.filter(regional_match("city", values["city"], "市"),
                                           regional_match("province", province))
        if values["crop"]:
            candidates = candidates.filter(protocol__crop=values["crop"])
        if values.get("variety"):
            candidates = candidates.filter(document__variety_id__iexact=values["variety"])
        if values.get("scenario"):
            candidates = candidates.filter(**{f'document__cultivation__{values["scenario"]}': True})
        rows = candidates.order_by(
            "document__region__province" if by_crop else "protocol__crop__name", "-created"
        )
    return render(request, "discovery.html", {
        "form": form, "by_crop": by_crop, "rows": rows, "values": values, "province": province,
        "farm_starter": farm_starter, "site": site,
    })
