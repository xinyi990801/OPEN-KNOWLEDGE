from io import StringIO
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import HarvestBatch, HarvestListing, HarvestOrder, Protocol, Trial
from .protocols import empty_document, save_version


class HarvestFlowTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_opengrow", stdout=StringIO())
        make_user = get_user_model().objects.create_user
        cls.grower = make_user("grower")
        cls.buyer = make_user("buyer")
        cls.other = make_user("other")
        protocol = Protocol.objects.create(crop_id="lettuce", method_id="personal", owner=cls.grower)
        doc = empty_document()
        doc["protocol_title"] = "未公开自种法"
        doc["region"]["regional_description"] = "个人地块细节"
        cls.version = save_version(protocol, doc, cls.grower)
        cls.trial = Trial.objects.create(version=cls.version, author=cls.grower, date=timezone.localdate(),
                                         observation="内部田间观察", outcome="success")

    def harvest(self):
        self.client.force_login(self.grower)
        url = reverse("new_harvest", args=[self.trial.pk])
        response = self.client.get(url)
        self.assertContains(response, "实际采收日期")
        data = {"submission": response.context["form"].initial["submission"], "date": timezone.localdate().isoformat(),
                "quantity": 4, "unit": "bag", "variety": "结球生菜", "harvested": True}
        self.assertEqual(self.client.post(url, data).status_code, 302)
        self.assertEqual(self.client.post(url, data).status_code, 302)
        return HarvestBatch.objects.get()

    def list_harvest(self):
        batch = self.harvest()
        sale_url = reverse("new_listing", args=[batch.pk])
        record = {"title": "本批生菜", "region": "北京市", "description": "自提", "unit_price": "5.50"}
        self.assertContains(self.client.post(sale_url, {**record, "quantity": 5}), "上架数量不能超过")
        self.assertEqual(self.client.post(sale_url, {**record, "quantity": 3}).status_code, 302)
        return HarvestListing.objects.get()

    def test_start_from_actual_trial_and_protect_private_data(self):
        path = reverse("version", args=[self.version.protocol_id, self.version.number])
        self.client.force_login(self.other)
        url = reverse("new_harvest", args=[self.trial.pk])
        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertNotContains(self.client.get(reverse("harvest_market")), "本批生菜")
        listing = self.list_harvest()
        self.assertContains(self.client.get(path), "记录实际采收")
        self.assertContains(self.client.get(reverse("my_harvest")), "查看商品")
        self.client.logout()
        listing_url = reverse("listing", args=[listing.pk])
        self.assertContains(self.client.get(reverse("harvest_market")), "本批生菜")
        self.assertContains(self.client.get(listing_url), "登录后购买")
        self.assertNotContains(self.client.get(listing_url), "内部田间观察")
        self.assertNotContains(self.client.get(listing_url), "个人地块细节")
        self.assertNotContains(self.client.get(listing_url), str(self.version.protocol_id))
        self.assertEqual(self.client.get(path).status_code, 404)

    def test_order_idempotency_inventory_cancellation_and_handover(self):
        listing = self.list_harvest()
        checkout = reverse("listing_checkout", args=[listing.pk])
        data = {"quantity": 2, "contact": "买家联络方式", "request_note": "周末领取", "submission": uuid4()}
        self.client.force_login(self.buyer)
        first = self.client.post(checkout, data)
        self.assertEqual(first.status_code, 302)
        self.assertEqual(self.client.post(checkout, data)["Location"], first["Location"])
        order = HarvestOrder.objects.get()
        self.assertEqual(str(order.total), "11.00")
        oversell = self.client.post(checkout, {**data, "submission": uuid4()})
        self.assertContains(oversell, "库存不足", status_code=400)
        listing.refresh_from_db()
        self.assertEqual(listing.remaining, 1)

        order_url = reverse("harvest_order", args=[order.pk])
        action = reverse("harvest_order_action", args=[order.pk])
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(order_url).status_code, 404)
        self.assertEqual(self.client.post(action, {"action": "cancel"}).status_code, 404)
        self.assertNotContains(self.client.get(reverse("listing", args=[listing.pk])), data["contact"])

        self.client.force_login(self.buyer)
        self.assertEqual(self.client.post(action, {"action": "cancel"}).status_code, 302)
        self.client.post(action, {"action": "cancel"})
        listing.refresh_from_db()
        self.assertEqual(listing.remaining, 3)
        new_response = self.client.post(checkout, {**data, "submission": uuid4()})
        self.assertEqual(new_response.status_code, 302)
        active = HarvestOrder.objects.get(status="pending")
        new_action = reverse("harvest_order_action", args=[active.pk])

        self.client.force_login(self.grower)
        self.client.post(new_action, {"action": "confirm"})
        active.refresh_from_db()
        self.assertEqual(active.status, "pending")
        self.client.post(new_action, {"action": "confirm", "handover": "周六下午约定地点自提。"})
        self.client.force_login(self.buyer)
        self.assertContains(self.client.get(new_response["Location"]), "周六下午约定地点自提")
        self.client.post(new_action, {"action": "complete"})
        active.refresh_from_db()
        self.assertEqual(active.status, "confirmed")
        self.client.force_login(self.grower)
        self.client.post(new_action, {"action": "complete"})
        active.refresh_from_db()
        listing.refresh_from_db()
        self.assertEqual(active.status, "completed")
        self.assertEqual(listing.remaining, 1)

    def test_paused_listing_prevents_new_orders(self):
        listing = self.list_harvest()
        state = reverse("listing_state", args=[listing.pk])
        checkout = reverse("listing_checkout", args=[listing.pk])
        order = {"quantity": 1, "contact": "买家联络方式", "submission": uuid4()}
        self.assertContains(self.client.post(checkout, order), "不能购买自己的商品", status_code=400)
        self.client.post(state, {"state": "pause"})
        self.client.force_login(self.buyer)
        self.assertNotContains(self.client.get(reverse("harvest_market")), "本批生菜")
        self.assertContains(self.client.post(checkout, order), "暂停出售或库存不足", status_code=400)
        self.assertFalse(HarvestOrder.objects.exists())
