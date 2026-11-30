from uuid import uuid4

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from . import shop_forms
from .models import HarvestBatch, HarvestListing, HarvestOrder, Trial
from .shop import list_harvest, place_order, update_order
from .views import form_response, readable


def listings():
    return HarvestListing.objects.select_related("batch__trial__version__protocol__crop", "batch__trial__author")


def order_records():
    return HarvestOrder.objects.select_related("listing__batch__trial__author")


def market(request):
    available = listings().filter(is_open=True, remaining__gt=0).order_by("-created")
    return render(request, "harvest_market.html", {"listings": available})


def listing_detail(request, pk):
    listing = get_object_or_404(listings(), pk=pk)
    owner = request.user.pk == listing.batch.trial.author_id
    version = listing.batch.trial.version
    public_version = (version if version.document["licensing"]["visibility"] == "public"
                      and version.protocol.visibility == "public" and readable(version, request.user) else None)
    trial = listing.batch.trial
    operations = ()
    if listing.publish_growing_records and trial.cycle_id:
        operations = trial.cycle.operations.filter(occurred_on__lte=listing.batch.date).select_related("source").order_by(
            "occurred_on", "pk"
        )
    order_form = shop_forms.OrderForm(initial={"submission": uuid4(), "quantity": 1})
    return render(request, "harvest_listing.html", {"listing": listing, "owner": owner,
                                                    "public_version": public_version, "order_form": order_form,
                                                    "operations": operations})



@login_required
@require_POST
def listing_record_visibility(request, pk):
    listing = get_object_or_404(HarvestListing, pk=pk, batch__trial__author=request.user)
    listing.publish_growing_records = request.POST.get("publish") == "yes"
    listing.save(update_fields=["publish_growing_records"])
    return redirect("listing", pk=pk)


@login_required
def add_harvest(request, trial_id):
    trial = get_object_or_404(Trial.objects.select_related("version__protocol__crop"), pk=trial_id,
                             author=request.user, version__protocol__owner=request.user,
                             version__protocol__method_id="personal")
    form = shop_forms.HarvestForm(request.POST or None, initial={"date": timezone.localdate(), "submission": uuid4()})
    if request.method == "POST" and form.is_valid():
        values = {key: form.cleaned_data[key] for key in ("date", "variety", "quantity", "unit")}
        HarvestBatch.objects.get_or_create(trial=trial, submission=form.cleaned_data["submission"], defaults=values)
        messages.success(request, "已记录实际采收。")
        return redirect("my_harvest")
    return form_response(request, form, "记录实际采收", "保存采收记录", base=trial.version)


@login_required
def my_harvest(request):
    batches = HarvestBatch.objects.filter(trial__author=request.user).select_related(
        "trial__version__protocol__crop", "listing").order_by("-date", "-pk")
    return render(request, "harvest_mine.html", {"batches": batches})


@login_required
def add_listing(request, batch_id):
    batch = get_object_or_404(HarvestBatch.objects.select_related("trial__version__protocol__crop", "listing"),
                             pk=batch_id, trial__author=request.user, trial__version__protocol__owner=request.user)
    if hasattr(batch, "listing"):
        return redirect("listing", pk=batch.listing.pk)
    crop = batch.trial.version.protocol.crop
    form = shop_forms.ListingForm(request.POST or None, initial={
        "title": f"{batch.variety or crop.name} · 本批采收", "quantity": min(batch.quantity, 100000)})
    if request.method == "POST" and form.is_valid():
        try:
            listing = list_harvest(batch.pk, request.user, form.cleaned_data)
            return redirect("listing", pk=listing.pk)
        except ValidationError as error:
            form.add_error(None, error)
    return form_response(request, form, "出售这批采收", "上架商品", harvest_batch=batch)


@login_required
@require_POST
def set_listing_open(request, pk):
    listing = get_object_or_404(listings(), pk=pk, batch__trial__author=request.user)
    value = request.POST.get("state")
    if value in {"open", "pause"}:
        HarvestListing.objects.filter(pk=listing.pk).update(is_open=value == "open")
    return redirect("listing", pk=pk)


@login_required
@require_POST
def checkout(request, pk):
    listing = get_object_or_404(listings(), pk=pk)
    form = shop_forms.OrderForm(request.POST)
    if form.is_valid():
        try:
            order = place_order(listing.pk, request.user, form.cleaned_data)
            messages.success(request, "订单已提交。确认后，你可以在订单里查看线下交付安排。")
            return redirect("harvest_order", pk=order.pk)
        except ValidationError as error:
            form.add_error(None, error)
    listing.refresh_from_db()
    return render(request, "harvest_listing.html", {"listing": listing,
        "owner": listing.batch.trial.author_id == request.user.pk, "order_form": form}, status=400)


@login_required
def my_orders(request):
    records = order_records().filter(Q(buyer=request.user) | Q(listing__batch__trial__author=request.user))
    return render(request, "harvest_orders.html", {"orders": records.order_by("-created")})


@login_required
def order_detail(request, pk):
    queryset = order_records().filter(Q(buyer=request.user) | Q(listing__batch__trial__author=request.user))
    order = get_object_or_404(queryset, pk=pk)
    return render(request, "harvest_order.html", {"order": order,
        "seller": order.listing.batch.trial.author_id == request.user.pk})


@login_required
@require_POST
def order_action(request, pk):
    form = shop_forms.OrderActionForm(request.POST)
    if form.is_valid():
        try:
            update_order(pk, request.user, form.cleaned_data["action"], form.cleaned_data["handover"])
            messages.success(request, "订单状态已更新。")
        except ValidationError as error:
            messages.error(request, error.messages[0])
    else:
        messages.error(request, "请检查订单操作以及交付信息。")
    return redirect("harvest_order", pk=pk)

