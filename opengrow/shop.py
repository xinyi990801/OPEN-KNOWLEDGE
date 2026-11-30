from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import F
from django.http import Http404
from django.shortcuts import get_object_or_404

from .models import HarvestBatch, HarvestListing, HarvestOrder


@transaction.atomic
def list_harvest(batch_id, owner, values):
    batch = get_object_or_404(HarvestBatch.objects.select_for_update(of=("self",)), pk=batch_id,
                             trial__author=owner, trial__version__protocol__owner=owner)
    if HarvestListing.objects.filter(batch=batch).exists():
        raise ValidationError("这批采收已经有商品记录。")
    if values["quantity"] > batch.quantity:
        raise ValidationError("上架数量不能超过这批实际采收数量。")
    return HarvestListing.objects.create(batch=batch, remaining=values["quantity"], **values)


@transaction.atomic
def place_order(listing_id, buyer, values):
    listing = get_object_or_404(HarvestListing.objects.select_for_update(of=("self",)).select_related("batch__trial"),
                                pk=listing_id)
    if listing.batch.trial.author_id == buyer.pk:
        raise ValidationError("不能购买自己的商品。")
    existing = HarvestOrder.objects.filter(listing=listing, buyer=buyer, submission=values["submission"]).first()
    if existing:
        return existing
    requested = values["quantity"]
    updated = HarvestListing.objects.filter(pk=listing.pk, is_open=True, remaining__gte=requested).update(
        remaining=F("remaining") - requested)
    if not updated:
        raise ValidationError("这批商品暂停出售或库存不足，请核对可购买数量。")
    return HarvestOrder.objects.create(listing=listing, buyer=buyer, unit_price=listing.unit_price, **values)


@transaction.atomic
def update_order(order_id, user, action, handover=""):
    # Take the listing lock first, in the same order used by checkout.
    initial = get_object_or_404(HarvestOrder.objects.select_related("listing__batch__trial"), pk=order_id)
    seller = initial.listing.batch.trial.author_id == user.pk
    buyer = initial.buyer_id == user.pk
    if not (buyer or seller):
        raise Http404
    listing = HarvestListing.objects.select_for_update(of=("self",)).get(pk=initial.listing_id)
    order = HarvestOrder.objects.select_for_update(of=("self",)).get(pk=order_id)
    transitions = {
        ("pending", "confirm"): ("confirmed", seller),
        ("confirmed", "complete"): ("completed", seller),
        ("pending", "cancel"): ("cancelled", buyer or seller),
        ("confirmed", "cancel"): ("cancelled", seller),
    }
    state, allowed = transitions.get((order.status, action), (None, False))
    if not allowed:
        raise ValidationError("订单状态已变化，或你没有执行此操作的权限。")
    order.status = state
    fields = ["status", "updated_at"]
    if action == "confirm":
        if not handover.strip():
            raise ValidationError("确认订单时，请填写交付时间或交付安排。")
        order.handover = handover
        fields.append("handover")
    if state == "cancelled":
        HarvestListing.objects.filter(pk=listing.pk).update(remaining=F("remaining") + order.quantity)
    order.save(update_fields=fields)
    return order

