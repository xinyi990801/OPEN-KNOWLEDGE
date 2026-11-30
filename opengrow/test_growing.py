from io import StringIO
from urllib.parse import urlencode

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase
from unittest import skip
from django.urls import reverse
from django.utils import timezone

from .management.commands.seed_opengrow import DEMO_IDS
from .models import GrowingCycle, GrowingOperation, GrowingSite, HarvestBatch, HarvestListing, Protocol, Trial


class GrowingFlowTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_opengrow", include_field=True, stdout=StringIO())
        cls.owner = get_user_model().objects.create_user("farm-owner")
        cls.other = get_user_model().objects.create_user("unrelated")
        cls.sample = Protocol.objects.get(pk=DEMO_IDS[0]).versions.first()

    @skip("产品转向阳台/家庭小院，隐藏农场功能；农场流程测试保留待恢复")
    def test_farm_plan_to_harvest_sale(self):
        self.assertContains(self.client.get(reverse("growing_directory")), "阳台园艺")
        self.assertContains(self.client.get(reverse("growing_directory")), "农场")
        self.client.force_login(self.owner)
        site_new = reverse("growing_site_new")
        self.assertEqual(self.client.post(site_new, {"kind": "farm", "name": "一号田", "province": "北京",
                                                    "city": "北京市", "has_rain_shelter": "unknown"}).status_code, 302)
        site = GrowingSite.objects.get()
        detail = reverse("growing_site", args=[site.pk])
        self.assertContains(self.client.get(detail + "?crop=lettuce"), "复制并开始一茬")
        self.assertContains(self.client.get(detail + "?crop=tomato"), "未找到匹配")
        self.assertEqual(self.client.get(detail + "?crop=invalid/").status_code, 404)
        copy_url = reverse("copy", args=[self.sample.protocol_id, self.sample.number]) + f"?growing_site={site.pk}"
        response = self.client.post(copy_url, {"title": "一号田生菜", "region": "北京市",
                                               "description": "田间试种"})
        self.assertEqual(response.status_code, 302)
        plan = Protocol.objects.get(owner=self.owner).versions.first()
        self.assertIn(f"?version={plan.pk}", response["Location"])
        today = timezone.localdate().isoformat()
        self.assertEqual(self.client.post(response["Location"], {"version": plan.pk, "started_on": today}).status_code, 302)
        cycle = GrowingCycle.objects.get()
        operation = reverse("growing_operation_new", args=[cycle.pk])
        self.assertContains(self.client.post(operation, {"practice": "chemical", "occurred_on": today}),
                            "请按实际产品标签填写")
        self.assertEqual(self.client.post(operation, {"practice": "compost", "occurred_on": today,
                                                       "input_name": "腐熟堆肥"}).status_code, 302)
        self.assertEqual(GrowingOperation.objects.count(), 1)
        cycle_url = reverse("growing_cycle", args=[cycle.pk])
        self.assertContains(self.client.get(cycle_url), "腐熟堆肥")
        trial_url = reverse("trial", args=[plan.protocol_id, plan.number]) + f"?cycle={cycle.pk}"
        self.assertRedirects(self.client.post(trial_url, {"date": today, "outcome": "success",
                                                         "observation": "记录用的试验数据"}), cycle_url)
        trial = Trial.objects.get(cycle=cycle)
        harvest_url = reverse("new_harvest", args=[trial.pk])
        submission = self.client.get(harvest_url).context["form"].initial["submission"]
        self.assertEqual(self.client.post(harvest_url, {"submission": submission, "date": today, "quantity": 3,
                                                        "unit": "bag", "harvested": True}).status_code, 302)
        batch = HarvestBatch.objects.get()
        sale = reverse("new_listing", args=[batch.pk])
        self.assertEqual(self.client.post(sale, {"title": "本茬测试", "region": "北京市", "quantity": 2,
                                                 "unit_price": "4.00"}).status_code, 302)
        self.assertEqual(HarvestListing.objects.get().batch.trial.cycle_id, cycle.pk)
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(cycle_url).status_code, 404)
        self.assertEqual(self.client.post(operation, {"practice": "compost", "occurred_on": today}).status_code, 404)

    def test_balcony_point_can_prefill_site(self):
        self.client.force_login(self.owner)
        url = reverse("growing_site_new") + "?" + urlencode({"kind": "balcony", "city": "杭州"})
        form = self.client.get(url).context["form"]
        self.assertEqual(form.initial["kind"], "balcony")
        self.assertEqual(form.initial["province"], "浙江省")
        self.assertEqual(form.initial["city"], "杭州")
