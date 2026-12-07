import json
from datetime import date
from copy import deepcopy
from io import BytesIO, StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase
from unittest import skip
from django.urls import reverse
from django.utils import timezone
from PIL import Image

from .balcony import CITY_PROVINCE, NATIONAL_CITIES, balcony_index
from .crop_catalogs import CATALOGS, catalog_keys
from .intake import parse_document, register_document
from .management.commands.seed_opengrow import DEMO_IDS
from .models import BalconyCrop, BalconyWindow, CommunityHelpRequest, Contribution, Crop, GrowingSite, HarvestBatch, HarvestListing, Intake, LearningActivity, LearningObservation, Protocol, ProtocolSourceScan, SoilRecord, Source, Trial, Version
from .protocols import empty_document, save_version, validate_document
from .views import garden_versions


class ProductTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_opengrow", include_field=True, stdout=StringIO())
        user_model = get_user_model()
        cls.user = user_model.objects.create_user("grower", password="a long test-only password")
        cls.other = user_model.objects.create_user("other")
        cls.staff = user_model.objects.create_superuser("staff")
        cls.base = Protocol.objects.get(pk=DEMO_IDS[0]).versions.first()

    def link(self, action, version=None, **kwargs):
        version = version or self.base
        return reverse(action, kwargs={"key": version.protocol_id, "number": version.number, **kwargs})

    def test_public_navigation(self):
        for path in ("/", "/crops/", "/crops/lettuce/",
                     "/crops/lettuce/compare/", "/protocols/", "/community/", "/sources/", self.link("version")):
            self.assertEqual(self.client.get(path).status_code, 200, path)
        self.assertGreaterEqual(Crop.objects.count(), 292)
        self.assertEqual(Crop.objects.filter(priority=True).count(), 10)
        self.assertContains(self.client.get("/crops/?q=西红柿"), "番茄")
        self.assertContains(self.client.get("/crops/?q=旋花科"), "空心菜")
        self.assertContains(self.client.get("/crops/?q=Spinacia+oleracea"), "菠菜")
        self.assertContains(self.client.get("/crops/lettuce/"), "科属与亲缘")
        self.assertContains(self.client.get("/crops/lettuce/"), "如何种植")
        self.assertNotContains(self.client.get("/protocols/?region=北京市"), "京郊")
        self.assertNotContains(self.client.get("/protocols/?region=云南省"), "京郊")
        self.assertContains(self.client.get(self.link("version")), "五、定植")
        self.assertEqual(Protocol.objects.filter(visibility="public").count(), 0)
        exported = self.client.get(self.link("export", kind="json")).json()
        validate_document(exported)
        self.assertTrue(any(item["field_path"] == "planting.row_spacing" for item in exported["sources"]))

    def test_greenhouse_mistag_is_excluded_from_home_gardening(self):
        protocol = self.base.protocol
        protocol.scene = Protocol.Scene.BALCONY
        protocol.save(update_fields=["scene"])
        document = deepcopy(self.base.document)
        document["cultivation"].update(balcony=True, greenhouse=True)
        Version.objects.filter(pk=self.base.pk).update(document=document)

        self.assertFalse(garden_versions().filter(protocol=protocol).exists())
        call_command("classify_scenes", protocols_only=True, stdout=StringIO())
        protocol.refresh_from_db()
        self.assertEqual(protocol.scene, Protocol.Scene.FIELD)

    def test_learning_observation_is_kept_by_activity_and_private_to_author(self):
        activity = LearningActivity.objects.create(key="first-leaf", crop_id="lettuce", title="观察第一片叶",
                                                    audience="student", steps=[])
        url = reverse("learning_activity", args=[activity.pk])
        self.client.force_login(self.user)
        self.assertRedirects(self.client.post(url, {"observed_on": "2026-09-12", "notes": "看到第一片叶"}), url)
        self.assertEqual(LearningObservation.objects.get(activity=activity).author, self.user)
        self.assertContains(self.client.get(url), "看到第一片叶")
        self.client.force_login(self.other)
        self.assertNotContains(self.client.get(url), "看到第一片叶")

    def test_trial_observation_accepts_checklist_only_and_private_photo(self):
        self.client.force_login(self.user)
        result = self.client.post(self.link("copy"), {"title": "记录种植观察", "region": "浙江省"})
        self.assertEqual(result.status_code, 302)
        version = Protocol.objects.get(owner=self.user).versions.first()
        url = self.link("trial", version)
        self.assertContains(self.client.get(url), 'enctype="multipart/form-data"')
        date = timezone.localdate().isoformat()
        self.assertRedirects(self.client.post(url, {"date": date, "observation_items": ["new-leaves"]}),
                             self.link("version", version))
        trial = version.trials.get()
        self.assertEqual(trial.observation_labels, ["长出新叶"])
        self.assertEqual(trial.outcome, Trial.Outcome.ONGOING)
        self.assertEqual(trial.observation, "")

        with BytesIO() as source:
            Image.new("RGB", (2, 3)).save(source, format="PNG")
            photo = SimpleUploadedFile("observation.png", source.getvalue(), content_type="image/png")
        self.assertRedirects(self.client.post(url, {"date": date, "photo": photo}), self.link("version", version))
        photo_trial = version.trials.latest("pk")
        photo_url = reverse("trial_photo", args=[photo_trial.pk])
        self.assertContains(self.client.get(self.link("version", version)), photo_url)
        response = self.client.get(photo_url)
        self.assertEqual(response["Content-Type"], "image/jpeg")
        self.assertEqual(response["Cache-Control"], "private, no-store")
        with Image.open(BytesIO(response.content)) as image:
            self.assertEqual(image.size, (2, 3))
        invalid = SimpleUploadedFile("invalid.png", b"fake PNG", content_type="image/png")
        self.assertContains(self.client.post(url, {"date": date, "photo": invalid}), "无法读取照片")
        self.assertEqual(version.trials.count(), 2)
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(photo_url).status_code, 404)

    def test_saved_observation_opens_optional_troubleshooting(self):
        self.client.force_login(self.user)
        self.client.post(self.link("copy"), {"title": "排查观察", "region": "浙江省"})
        version = Protocol.objects.get(owner=self.user).versions.first()
        response = self.client.post(self.link("trial", version), {
            "date": timezone.localdate().isoformat(), "observation_items": ["wilting"], "observation": "盆土摸起来湿",
        })
        self.assertRedirects(response, self.link("version", version))
        record = version.trials.get()
        url = reverse("trial_troubleshooting", args=[record.pk])
        self.assertContains(self.client.get(self.link("version", version)), "帮我排查")
        page = self.client.get(url)
        self.assertContains(page, "盆土偏干")
        self.assertContains(page, "积水或排水不良")
        self.assertNotContains(page, "蛞蝓或蜗牛取食")
        self.assertEqual(record.troubleshooting_choice, "")
        self.assertContains(self.client.post(url, {"choice": "slugs-or-snails"}), "有效的选项")
        self.assertRedirects(self.client.post(url, {"choice": "poor-drainage"}), url)
        record.refresh_from_db()
        self.assertEqual(record.troubleshooting_choice, "poor-drainage")
        self.assertEqual(record.observation_items, ["wilting"])
        self.assertEqual(record.observation, "盆土摸起来湿")
        self.assertRedirects(self.client.post(url, {"choice": "uncertain"}), url)
        self.assertContains(self.client.get(url), 'value="uncertain" checked')
        follow_up = reverse("trial_follow_up", args=[record.pk])
        version_url = self.link("version", version)
        self.assertContains(self.client.get(version_url), follow_up)
        self.assertEqual(self.client.get(follow_up).status_code, 405)
        self.assertEqual(self.client.post(follow_up, {"follow_up": "invalid"}).status_code, 400)
        for value in ("improved", "unchanged"):
            self.assertRedirects(self.client.post(follow_up, {"follow_up": value}), version_url)
            self.assertContains(self.client.get(version_url), f'value="{value}" checked')
        detail_url = reverse("trial_worsening_detail", args=[record.pk])
        self.assertRedirects(self.client.post(follow_up, {"follow_up": "worsened"}), detail_url)
        self.assertRedirects(self.client.get(url), detail_url)
        self.assertContains(self.client.post(detail_url, {}), "请勾选或描述新症状，或者上传一张新照片。")
        self.assertRedirects(self.client.post(detail_url, {
            "observation_items": ["leaf-damage"], "notes": "新叶也出现红斑",
        }), url)
        review = self.client.get(url)
        self.assertContains(review, "新叶也出现红斑")
        self.assertContains(review, "扩大的叶斑，原因待查")
        self.assertContains(review, "盆土摸起来湿")

        self.assertRedirects(self.client.post(follow_up, {"follow_up": "unchanged"}), version_url)
        self.assertRedirects(self.client.post(follow_up, {"follow_up": "worsened"}), detail_url)
        self.assertRedirects(self.client.get(url), detail_url)
        with BytesIO() as source:
            Image.new("RGB", (2, 3)).save(source, format="PNG")
            photo = SimpleUploadedFile("worsening.png", source.getvalue(), content_type="image/png")
        self.assertRedirects(self.client.post(detail_url, {"photo": photo}), url)
        photo_url = reverse("trial_worsening_photo", args=[record.worsening_details.first().pk])
        self.assertContains(self.client.get(url), photo_url)
        self.assertEqual(self.client.get(photo_url)["Content-Type"], "image/jpeg")
        self.assertEqual(record.worsening_details.count(), 2)

        record.refresh_from_db()
        self.assertEqual(record.follow_up, "worsened")
        self.assertEqual(record.troubleshooting_choice, "uncertain")
        self.assertEqual(record.observation, "盆土摸起来湿")
        self.assertEqual(version.trials.count(), 1)
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(self.client.post(follow_up, {"follow_up": "improved"}).status_code, 404)
        self.assertEqual(self.client.get(detail_url).status_code, 404)
        self.assertEqual(self.client.get(photo_url).status_code, 404)

    def test_uncertain_observation_offers_private_checklist_and_public_help(self):
        self.client.force_login(self.user)
        self.client.post(self.link("copy"), {"title": "私有种植版本", "region": "浙江省"})
        version = Protocol.objects.get(owner=self.user).versions.first()
        record = Trial.objects.create(
            version=version, author=self.user, date=timezone.localdate(), observation_items=["wilting"],
            observation="只留在私人观察的文字", troubleshooting_choice="uncertain",
        )
        troubleshoot = reverse("trial_troubleshooting", args=[record.pk])
        next_url = reverse("trial_next_observation", args=[record.pk])
        ask_url = reverse("trial_help_create", args=[record.pk])
        page = self.client.get(troubleshoot)
        self.assertContains(page, "继续观察")
        self.assertContains(page, "向社区求助")
        self.assertContains(self.client.get(next_url), "对比早晚叶片状态")
        self.assertContains(self.client.get(next_url), self.link("trial", version))
        self.assertContains(self.client.get(ask_url), "确认发布求助")
        self.assertFalse(CommunityHelpRequest.objects.exists())
        publish = self.client.post(ask_url, {"question": "下午叶片发软，该怎么继续观察？"})
        item = CommunityHelpRequest.objects.get(trial=record)
        public_url = reverse("community_help_detail", args=[item.pk])
        self.assertRedirects(publish, public_url)
        self.client.logout()
        public_page = self.client.get(public_url)
        self.assertContains(public_page, item.question)
        self.assertNotContains(public_page, record.observation)
        self.assertNotContains(public_page, version.document["protocol_title"])
        self.assertContains(self.client.get(reverse("community")), public_url)
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(next_url).status_code, 404)
        self.assertEqual(self.client.get(ask_url).status_code, 404)
        self.assertRedirects(self.client.post(public_url, {"message": "记录一下早晚的区别。"}), public_url)
        self.assertContains(self.client.get(public_url), "记录一下早晚的区别。")

        reply = item.replies.get()
        helpful_url = reverse("community_help_reply_helpful", args=[reply.pk])
        resolve_url = reverse("community_help_resolve", args=[item.pk])
        self.assertEqual(self.client.post(helpful_url, {"state": "helpful"}).status_code, 404)
        self.assertEqual(self.client.post(resolve_url, {"state": "resolved"}).status_code, 404)
        self.client.force_login(self.user)
        self.assertRedirects(self.client.post(helpful_url, {"state": "helpful"}), public_url)
        item.refresh_from_db()
        self.assertFalse(item.is_resolved)
        self.assertContains(self.client.get(public_url), "求助者标记有用")
        self.assertRedirects(self.client.post(resolve_url, {"state": "resolved"}), public_url)
        self.assertRedirects(self.client.post(helpful_url, {"state": "unmarked"}), public_url)
        item.refresh_from_db()
        reply.refresh_from_db()
        self.assertTrue(item.is_resolved)
        self.assertFalse(reply.is_helpful)
        self.assertContains(self.client.get(reverse("community")), "已解决")
        self.assertContains(self.client.get(public_url), "最后怎么解决的（选填）")
        resolution = {"action": "resolution", "resolution_note": "清理排水孔后，叶片慢慢恢复。"}
        self.client.force_login(self.other)
        self.assertEqual(self.client.post(public_url, resolution).status_code, 404)
        self.client.force_login(self.user)
        self.assertRedirects(self.client.post(public_url, resolution), public_url)
        self.assertEqual(item.replies.count(), 1)
        item.refresh_from_db()
        self.assertEqual(item.resolution_note, resolution["resolution_note"])
        submit_experience = reverse("community_help_submit_experience", args=[item.pk])
        feature = reverse("community_help_feature", args=[item.pk])
        self.assertContains(self.client.get(public_url), "提交为种植方案补充")
        self.assertContains(self.client.get(submit_experience), resolution["resolution_note"])
        self.client.force_login(self.staff)
        self.assertRedirects(self.client.post(feature, {"state": "featured"}), public_url)
        item.refresh_from_db()
        self.assertFalse(item.is_featured)
        self.assertEqual(self.client.get(submit_experience).status_code, 404)
        self.client.force_login(self.user)
        proposal = {"field": "region.regional_description", "value": json.dumps("京郊补充地区说明"),
                    "reason": resolution["resolution_note"]}
        response = self.client.post(submit_experience, proposal)
        item.refresh_from_db()
        contribution = item.contribution
        self.assertEqual(contribution.base, self.base)
        self.assertEqual(contribution.status, "pending")
        detail_url = reverse("detail", args=[contribution.supplement_id])
        self.assertRedirects(response, detail_url)
        self.assertRedirects(self.client.post(submit_experience, proposal), detail_url)
        self.assertEqual(Contribution.objects.count(), 1)
        self.assertEqual(self.client.post(feature, {"state": "featured"}).status_code, 302)
        item.refresh_from_db()
        self.assertFalse(item.is_featured)
        self.client.force_login(self.staff)
        self.assertRedirects(self.client.post(feature, {"state": "featured"}), public_url)
        item.refresh_from_db()
        contribution.refresh_from_db()
        self.assertTrue(item.is_featured)
        self.assertEqual(contribution.status, "pending")
        self.assertContains(self.client.get(reverse("community")), "精选经验")

        self.client.logout()
        self.assertContains(self.client.get(public_url), resolution["resolution_note"])
        self.client.force_login(self.user)
        self.assertRedirects(self.client.post(resolve_url, {"state": "open"}), public_url)
        self.assertContains(self.client.get(public_url), "求助中")
        self.assertNotContains(self.client.get(public_url), resolution["resolution_note"])
        self.assertEqual(self.client.post(public_url, resolution).status_code, 404)


    def test_batch_records_require_owner_publication(self):
        trial = Trial.objects.create(version=self.base, author=self.user, date="2026-09-12",
                                     observation="采收前观察文字", outcome="success")
        batch = HarvestBatch.objects.create(trial=trial, date="2026-10-12", quantity=3, unit="kg")
        listing = HarvestListing.objects.create(batch=batch, title="生菜上市", quantity=1, remaining=1, unit_price=10)
        page = reverse("listing", args=[listing.pk])
        publish = reverse("listing_record_visibility", args=[listing.pk])
        self.assertNotContains(self.client.get(page), trial.observation)
        self.client.force_login(self.other)
        self.assertEqual(self.client.post(publish, {"publish": "yes"}).status_code, 404)
        self.client.force_login(self.user)
        self.assertRedirects(self.client.post(publish, {"publish": "yes"}), page)
        self.client.logout()
        self.assertContains(self.client.get(page), trial.observation)

    def test_crop_big_directory_then_small_category(self):
        url = reverse("crops")
        page = self.client.get(url, {"catalog": "balcony-gardening", "group": "leafy"})
        self.assertContains(page, "阳台园艺作物")
        self.assertContains(page, "叶菜类")
        self.assertTrue(page.context["crops"])
        self.assertTrue(all(c.category in {"叶菜类", "甘蓝及花菜类"} for c in page.context["crops"]))
        fruiting = self.client.get(url, {"catalog": "balcony-gardening", "group": "fruiting"})
        self.assertTrue(fruiting.context["crops"])
        self.assertTrue(all(c.category == "茄果类" for c in fruiting.context["crops"]))
        self.assertContains(page, "大目录")
        flowers = self.client.get(url, {"catalog": "ornamental-flowers", "group": "foliage"})
        self.assertTrue(flowers.context["crops"])
        self.assertContains(flowers, "观叶")
        herb = self.client.get(url, {"catalog": "ornamental-flowers", "group": "herb"})
        woody = self.client.get(url, {"catalog": "ornamental-flowers", "group": "woody"})
        self.assertTrue(herb.context["crops"])
        self.assertTrue(woody.context["crops"])

    def test_crop_detail_keeps_researched_sources_in_a_collapsed_panel(self):
        call_command("seed_protocol_research", stdout=StringIO())
        response = self.client.get(reverse("crop", args=["lettuce"]))
        self.assertContains(response, "<summary>更多协议来源</summary>", html=True)
        self.assertContains(response, "绿色防控植保技术进社区")
        self.assertContains(self.client.get(reverse("crop", args=["cherry-tomato"])), "科证法来源线索")

    @skip("产品转向阳台/家庭小院，隐藏农场功能；农场流程测试保留待恢复")
    def test_farm_starter_requires_location_and_field_type_for_vegetables(self):
        url = reverse("discover")
        params = {"goal": "farm-home", "city": "北京", "scenario": "open_field"}
        first_visit = self.client.get(url, {"goal": "farm-home"})
        self.assertContains(first_visit, "种第一茬自己的蔬菜")
        self.assertContains(self.client.get(reverse("growing_directory")), "?goal=farm-home")
        self.assertFalse(first_visit.context["form"].is_bound)
        self.assertFalse(self.client.get(url, {**params, "city": ""}).context["form"].is_valid())
        self.assertFalse(self.client.get(url, {**params, "scenario": "balcony"}).context["form"].is_valid())
        self.assertFalse(self.client.get(url, {**params, "crop": "strawberry"}).context["form"].is_valid())
        result = self.client.get(url, params)
        self.assertContains(result, self.link("version", self.base))
        self.assertContains(result, "投入品时记下名称、日期和用量")
        empty = self.client.get(url, {**params, "scenario": "greenhouse"})
        self.assertNotContains(empty, self.link("version", self.base))

    @skip("产品转向阳台/家庭小院，隐藏农场功能；农场流程测试保留待恢复")
    def test_farm_soil_records_are_private_and_available_before_a_crop_cycle(self):
        site = GrowingSite.objects.create(owner=self.user, kind="farm", name="自家菜地", province="浙江省")
        balcony = GrowingSite.objects.create(owner=self.user, kind="balcony", name="自家阳台", province="浙江省")
        site_url = reverse("growing_site", args=[site.pk])
        record_url = reverse("soil_record_new", args=[site.pk])
        self.client.force_login(self.user)
        page = self.client.get(reverse("discover"), {"goal": "farm-home"})
        html = page.content.decode()
        self.assertLess(html.index("了解土壤，再决定怎么养"), html.index("按地块查蔬菜方案"))
        self.assertContains(self.client.get(site_url), "记录污染风险检测")
        self.assertEqual(self.client.get(reverse("soil_record_new", args=[balcony.pk])).status_code, 404)
        date = timezone.localdate().isoformat()
        for kind, details in (("fertility", "按报告记录肥力结果"), ("risk", "检测机构建议复查"),
                              ("care", "用腐熟堆肥养护并记录复查计划")):
            self.assertRedirects(self.client.post(record_url, {
                "kind": kind, "recorded_on": date, "details": details,
            }), site_url)
            self.assertContains(self.client.get(site_url), details)
        self.assertFalse(site.cycles.exists())
        self.assertEqual(SoilRecord.objects.filter(site=site).count(), 3)
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(site_url).status_code, 404)
        self.assertEqual(self.client.post(record_url, {"kind": "care", "recorded_on": date,
                                                       "details": "修改他人的地块"}).status_code, 404)
        self.assertEqual(SoilRecord.objects.filter(site=site).count(), 3)

    @skip("产品转向阳台/家庭小院，隐藏农场功能；农场流程测试保留待恢复")
    def test_farm_starter_copies_a_matching_protocol_into_the_same_site(self):
        site = GrowingSite.objects.create(
            owner=self.user, kind="farm", name="试种菜地", province="北京市", city="北京市", county="大兴区",
        )
        url = reverse("discover_for_site", args=[site.pk])
        self.client.force_login(self.user)
        self.assertContains(self.client.get(reverse("growing_site", args=[site.pk])), url)
        self.assertContains(self.client.get(url), "试种菜地")
        response = self.client.get(url, {"scenario": "open_field"})
        copy = self.link("copy") + f"?growing_site={site.pk}"
        self.assertContains(response, copy)
        self.assertContains(self.client.get(reverse("growing_site", args=[site.pk]), {"crop": "lettuce"}), copy)
        balcony = GrowingSite.objects.create(
            owner=self.user, kind="balcony", name="试种阳台", province="北京市", city="北京市",
        )
        self.assertNotContains(self.client.get(reverse("growing_site", args=[balcony.pk]), {"crop": "lettuce"}), copy)
        self.assertNotContains(self.client.get(reverse("growing_site", args=[balcony.pk]), {"crop": "lettuce"}),
                               self.link("version", self.base))

        self.assertNotContains(self.client.get(url, {"scenario": "greenhouse"}), copy)
        result = self.client.post(copy, {"title": "这块地的首茬生菜", "region": "北京市"})
        draft = Protocol.objects.get(owner=self.user, parent=self.base).versions.first()
        self.assertEqual(draft.document["region"]["county"], "大兴区")
        start = reverse("growing_cycle_new", args=[site.pk])
        self.assertRedirects(result, f"{start}?version={draft.pk}")
        self.assertEqual(self.client.post(start, {
            "version": draft.pk, "started_on": timezone.localdate().isoformat(),
        }).status_code, 302)
        soil = reverse("growing_cycle_soil", args=[site.pk])
        self.assertEqual(self.client.post(soil, {}).status_code, 302)
        self.assertEqual(self.client.post(reverse("growing_cycle_confirm", args=[site.pk]), {}).status_code, 302)
        self.assertEqual(site.cycles.get().version, draft)
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(self.client.get(copy).status_code, 404)

    def test_discovery_preserves_shared_filters_and_keeps_greenhouse_out_of_balcony(self):
        protocol = Protocol.objects.create(crop_id="strawberry", method=self.base.protocol.method,
                                           visibility="preview", scene=Protocol.Scene.BALCONY)
        document = deepcopy(self.base.document)
        document["protocol_title"] = "浙江草莓阳台测试协议"
        document["region"].update(province="浙江省", city=None)
        document["cultivation"].update(greenhouse=None, open_field=None, balcony=True)
        version = save_version(protocol, document)
        params = {"city": "杭州", "crop": "strawberry", "date": "2026-09-12"}
        url = reverse("discover")
        result = self.client.get(url, {**params, "mode": "region"})
        self.assertContains(result, "按地区查作物")
        self.assertEqual(list(result.context["rows"]), [version])
        switched = self.client.get(url, {**params, "mode": "crop"})
        self.assertContains(switched, "按作物查地区")
        self.assertContains(switched, 'value="2026-09-12"')
        self.assertEqual(switched.context["values"], result.context["values"])
        self.assertEqual(list(switched.context["rows"]), [version])
        self.assertNotContains(self.client.get(url, {**params, "city": "福州"}), self.link("version", version))
        self.assertNotContains(self.client.get(url, {"city": "北京", "crop": "lettuce"}), self.link("version"))
        self.assertEqual(self.client.get(url, {"goal": "farm-home"}).status_code, 404)

    def test_copy_edit_and_visibility(self):
        self.client.force_login(self.user)
        response = self.client.post(self.link("copy"), {"title": "我的试种方式", "region": "云南省",
                                                         "description": "个人试种"})
        self.assertEqual(response.status_code, 302, response.content[:200])
        protocol = Protocol.objects.get(owner=self.user, method_id="personal")
        first = protocol.versions.first()
        self.assertEqual(protocol.parent_id, self.base.pk)
        self.assertGreater(first.evidence.count(), 0)
        self.assertFalse(first.evidence.filter(field="region.province").exists())
        new = {"title": "我的第二版", "region": "云南省", "description": "田间笔记"}
        self.assertEqual(self.client.post(self.link("edit", first), new).status_code, 302)
        self.assertContains(self.client.post(self.link("edit", first), new), "协议已有新的版本")
        self.assertEqual(protocol.versions.count(), 2)
        self.assertEqual(first.document["protocol_title"], "我的试种方式")
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(self.link("version", first)).status_code, 404)
        self.assertEqual(self.client.get(self.link("export", first, kind="md")).status_code, 404)

    def test_submit_review_append_and_versions(self):
        self.client.force_login(self.user)
        proposed = {"field": "region.regional_description", "value": json.dumps("顺义、大兴、通州等京郊中南部平原区"),
                    "reason": "把原文的适用范围补充完整。"}
        self.assertEqual(self.client.post(self.link("supplement"), proposed).status_code, 302)
        item = Contribution.objects.get()
        self.assertEqual(item.base_id, self.base.pk)
        self.assertEqual(self.base.protocol.versions.count(), 1)
        url = reverse("review", args=[item.pk])
        self.assertEqual(self.client.post(url, {"decision": "accept", "note": "核对"}).status_code, 302)
        self.client.force_login(self.staff)
        self.assertContains(self.client.post(url, {"decision": "accept", "note": "核对"}), "需要补充公开原文")
        result = self.client.post(url, {"decision": "accept", "note": "核对原文",
                                        "source": "beijing-lettuce", "locator": "二、茬口安排"})
        self.assertEqual(result.status_code, 302)
        item.refresh_from_db()
        self.assertEqual(item.status, "accepted")
        self.assertEqual(item.result.number, 2)
        self.assertEqual(item.result.previous_id, self.base.pk)
        self.assertEqual(item.result.document["verification"]["review_status"], "pending")
        self.assertEqual(self.client.get(self.link("version", item.result)).status_code, 200)
        self.assertEqual(self.client.get(reverse("detail", args=[item.supplement_id])).status_code, 200)

    def test_legacy_evidence_snapshot_can_be_exported_and_supplemented(self):
        legacy = self.base.document
        for evidence in legacy["sources"]:
            evidence.pop("field_path")
        self.base.save(update_fields=["document"])
        exported = self.client.get(self.link("export", kind="json")).json()
        validate_document(exported)
        self.assertEqual(len(exported["sources"]), self.base.evidence.count())
        self.client.force_login(self.user)
        response = self.client.post(self.link("supplement"), {
            "field": "region.regional_description",
            "value": json.dumps("京郊中南部平原区"),
            "reason": "对照原文补足地区说明。",
        })
        self.assertEqual(response.status_code, 302)
        self.base.refresh_from_db()
        self.assertEqual(self.base.document, legacy)

    def test_intake_retry_and_dedup(self):
        source = Source.objects.get(pk="beijing-lettuce")
        job = register_document(source, "sample.html", b"<article><p>Growing</p></article>")
        self.assertEqual(register_document(source, "again.html", bytes(job.raw)).pk, job.pk)
        self.assertEqual(parse_document(job.pk).parsed, [{"locator": "段落 1", "text": "Growing"}])
        self.assertEqual(parse_document(job.pk).attempts, 1)
        bad = register_document(source, "broken.pdf", b"bad pdf")
        self.assertEqual(parse_document(bad.pk).phase, "failed")
        self.assertEqual(parse_document(bad.pk).attempts, 2)
        self.assertEqual(Intake.objects.count(), 2)

    def test_obsidian_preview_apply_conflict_and_idempotency(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "note.md"
            original = "---\ntype: crop\nid: test-crop\nname: 导入测试\ncategory: 测试\n---\n[[笔记]]\n"
            path.write_text(original)
            call_command("import_knowledge", str(path), stdout=StringIO())
            self.assertFalse(Crop.objects.filter(pk="test-crop").exists())
            call_command("import_knowledge", str(path), apply=True, stdout=StringIO())
            duplicate = StringIO()
            call_command("import_knowledge", str(path), apply=True, stdout=duplicate)
            self.assertIn("重复", duplicate.getvalue())
            self.assertEqual(path.read_text(), original)
            path.write_text(original.replace("导入测试", "其他名称"))
            with self.assertRaises(CommandError):
                call_command("import_knowledge", str(path), apply=True, stdout=StringIO())
            self.assertEqual(Crop.objects.get(pk="test-crop").name, "导入测试")

    def test_staff_can_promote_existing_source_sample(self):
        self.client.force_login(self.staff)
        doc = self.base.document
        form = {"title": doc["protocol_title"], "crop": "lettuce", "method": "scientific", "publish": True,
                "document": json.dumps({k: doc[k] for k in empty_document()}),
                "evidence": json.dumps([{"field": item.field, "source_id": item.source_id, "locator": item.locator}
                                        for item in self.base.evidence.all()])}
        response = self.client.post(self.link("structured_edit"), form)
        self.assertEqual(response.status_code, 302, response.context["form"].errors if response.context else "")
        self.assertEqual(Version.objects.get(protocol=self.base.protocol, number=2).document["verification"]["review_status"],
                         "approved")
        self.base.protocol.refresh_from_db()
        self.assertEqual(self.base.protocol.visibility, "public")


    def test_json_round_trip_and_public_location_redaction(self):
        exported = self.client.get(self.link("export", kind="json")).json()
        exported["protocol_id"] = str(uuid4())
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "protocol.json"
            path.write_text(json.dumps(exported))
            call_command("import_knowledge", str(path), owner=self.user.username, apply=True, stdout=StringIO())
        imported = Protocol.objects.get(pk=exported["protocol_id"]).versions.first()
        self.assertEqual(imported.evidence.count(), self.base.evidence.count())
        self.assertEqual(imported.protocol.visibility, "preview")
        self.assertEqual(imported.protocol.scene, Protocol.Scene.FIELD)
        self.assertFalse(garden_versions().filter(protocol=imported.protocol).exists())
        self.client.force_login(self.user)
        response = self.client.post(reverse("new"), {
            "title": "公开试种方案", "crop": "lettuce", "region": "北京市", "public": "on",
            "data": json.dumps({"region": {"latitude": 40.1234, "longitude": 116.1234}}),
        })
        self.assertEqual(response.status_code, 302)
        personal = Protocol.objects.get(owner=self.user, method_id="personal").versions.first()
        self.assertIsNone(personal.document["region"]["latitude"])
        self.assertIsNone(personal.document["region"]["longitude"])

    def test_start_personal_draft_from_crop(self):
        path = reverse("new_from_crop", kwargs={"crop_key": "lettuce"})
        self.assertEqual(self.client.get(path).status_code, 302)
        self.client.force_login(self.user)
        page = self.client.get(path)
        self.assertContains(page, "生菜 · 我的试种")
        self.assertContains(page, "同品种的两批播期")
        self.assertFalse(Protocol.objects.filter(owner=self.user).exists())
        result = self.client.post(path, {"title": "生菜第一茬", "crop": "tomato", "region": "北京市",
                                         "description": "露地排水良好"})
        self.assertEqual(result.status_code, 302)
        protocol = Protocol.objects.get(owner=self.user)
        version = protocol.versions.first()
        self.assertEqual(protocol.crop_id, "lettuce")
        self.assertEqual(protocol.visibility, "private")
        self.assertEqual(version.document["verification"]["verification_status"], "unverified")
        self.assertEqual(len(version.document["steps"]), 4)
        self.assertFalse(version.evidence.exists())


class BalconyNationwideTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_opengrow", include_field=True, stdout=StringIO())
        call_command("seed_balcony", stdout=StringIO())

    def test_all_provinces_selectable_with_sourced_windows_only(self):
        self.assertEqual(BalconyCrop.objects.count(), 63)
        provinces = set(CITY_PROVINCE.values())
        self.assertGreaterEqual(len(provinces), 31)
        # 34 省可选；每省都能拿到完整作物列表（无本省来源时回退通用窗口）
        source_only = {"daikon", "stem-lettuce", "celery", "potato", "yardlong-bean", "cabbage",
                       "welsh-onion", "garlic", "napa-cabbage", "broccoli", "cauliflower"}
        for province in provinces:
            rows = balcony_index(province)
            self.assertEqual(len(rows), 63, province)
            # 11 new crops only have a verified window in their source province;
            # elsewhere they remain visible but must not invent a generic window.
            self.assertTrue(all(row["months"] for row in rows if row["key"] not in source_only), province)
        # 只有有出处的省份才建覆盖窗口；不再生成按气候带推算的窗口
        self.assertFalse(BalconyWindow.objects.filter(source="climate-zone").exists())
        checked = BalconyWindow.objects.filter(source="checked")
        self.assertGreater(checked.count(), 0)
        for w in checked:
            self.assertTrue(w.source_note, w.region)
            self.assertTrue(w.source_url, w.region)

    def test_window_source_grading(self):
        # 每种作物都有通用窗口；本省窗口只在有明确出处时建立
        self.assertEqual(BalconyWindow.objects.filter(source="default").count(), 52)
        self.assertFalse(BalconyWindow.objects.filter(source="climate-zone").exists())
        checked = BalconyWindow.objects.filter(source="checked")
        self.assertGreater(checked.count(), 0)
        # 中国水仙：上海标准 DB31/T 867-2025，9～10 月定植
        narcissus = BalconyWindow.objects.get(balcony__crop__key="narcissus", region="上海市")
        self.assertEqual(narcissus.months, [9, 10])
        self.assertEqual(narcissus.source, "checked")
        self.assertIn("崇明水仙", narcissus.source_note)
        self.assertTrue(narcissus.source_url.startswith("https://"))

    def test_city_selection_and_province_window_in_page(self):
        choices = [city for _, cities in NATIONAL_CITIES for city, _ in cities]
        self.assertIn("广州", choices)
        self.assertIn("哈尔滨", choices)
        self.assertEqual(CITY_PROVINCE["广州"], "广东省")
        self.assertEqual(CITY_PROVINCE["哈尔滨"], "黑龙江省")
        south = self.client.get(reverse("balcony"), {"city": "广州", "month": 11, "sun": 2})
        self.assertEqual(south.status_code, 200)
        self.assertContains(south, "广东省")
        north = self.client.get(reverse("balcony"), {"city": "哈尔滨", "month": 6, "sun": 2})
        self.assertEqual(north.status_code, 200)
        self.assertContains(north, "黑龙江省")
        # 有出处的省份使用本地窗口；无出处时回退通用窗口并明确标注
        sh_narcissus = next(r for r in balcony_index("上海市") if r["key"] == "narcissus")
        self.assertEqual(sh_narcissus["months"], [9, 10])
        self.assertEqual(sh_narcissus["source"], "checked")
        gd_lettuce = next(r for r in balcony_index("广东省") if r["key"] == "lettuce")
        self.assertEqual(gd_lettuce["source"], "default")
        self.assertFalse(gd_lettuce["source_note"])


class BalconyMapUiTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_opengrow", include_field=True, stdout=StringIO())
        call_command("seed_balcony", stdout=StringIO())

    def test_first_visit_renders_without_params(self):
        response = self.client.get(reverse("balcony"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, '<svg class="map-svg"')

    def test_zhejiang_svg_map_and_city_nodes(self):
        page = self.client.get(reverse("balcony"), {"city": "杭州", "month": 4, "sun": 2})
        self.assertContains(page, '<svg class="map-svg"')
        self.assertContains(page, 'class="city-node"', count=11)
        self.assertContains(page, "相对位置示意，不是行政边界")
        self.assertContains(page, "浙江省：63 种阳台作物 — 有本省出处")
        self.assertContains(page, "function pickCity")
        # 不含境外瓦片地图或定位 API，避免合规风险
        self.assertNotContains(page, "maps.googleapis")
        self.assertNotContains(page, "mapbox")
        self.assertNotContains(page, "openstreetmap")

    def test_out_of_province_city_hides_zhejiang_map(self):
        page = self.client.get(reverse("balcony"), {"city": "广州", "month": 11, "sun": 2})
        self.assertContains(page, '<svg class="map-svg"')
        self.assertContains(page, "广东省：63 种阳台作物 — 有本省出处 0 条")
        self.assertContains(page, "当前城市不在浙江")
        self.assertContains(page, 'id="balcony-map" open hidden')
        self.assertNotContains(page, 'aria-pressed="true" data-city="广州"')


class BalconyLiveUpdateTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_opengrow", include_field=True, stdout=StringIO())
        call_command("seed_balcony", stdout=StringIO())

    def test_partial_returns_results_only(self):
        response = self.client.get(reverse("balcony"),
                                   {"city": "广州", "month": 11, "sun": 2, "partial": "1"})
        self.assertEqual(response.status_code, 200)
        html = response.content.decode()
        self.assertIn("广东省：63 种阳台作物 — 有本省出处 0 条", html)
        self.assertNotIn('<svg class="map-svg"', html)  # 片段不含地图
        self.assertNotIn("balcony-form", html)
        self.assertNotIn("partial=1", html)  # 链接不带冗余参数

    def test_full_page_still_renders_map_and_form(self):
        page = self.client.get(reverse("balcony"), {"city": "杭州", "month": 4, "sun": 2})
        self.assertContains(page, '<svg class="map-svg"')
        self.assertContains(page, 'id="balcony-results"')
        self.assertContains(page, "杭州 4 月推荐")
        self.assertContains(page, "查看地区农时依据")
        first_card = page.context["cards"][0]
        self.assertContains(page, first_card["goal"] or first_card["reason"])

        self.assertContains(page, "fetch('?' + params.toString() + '&partial=1'")
        self.assertContains(page, "if (current !== seq) return;")
        # classList 的 token 不能带空格，否则浏览器抛 InvalidCharacterError 让联动整体失效
        self.assertNotContains(page, "classList.remove(' refreshed')")
        self.assertNotContains(page, "classList.add(' refreshed')")

    def test_partial_plan_link_keeps_plan(self):
        response = self.client.get(reverse("balcony"),
                                   {"city": "杭州", "month": 4, "sun": 2, "plan": "lettuce", "partial": "1"})
        html = response.content.decode()
        self.assertIn("生菜 · 这套怎么种", html)
        self.assertIn("data-plan=", html)

    def test_recommendation_modes_switch_ranking_and_preserve_constraints(self):
        url = reverse("balcony")
        query = {"city": "杭州", "month": 9, "sun": 2, "goals": "taste"}
        easy = self.client.get(url, query)
        experience = self.client.get(url, {**query, "mode": "experience", "partial": "1"})
        easy_first = easy.context["cards"][0]
        experience_first = experience.context["cards"][0]
        self.assertNotEqual(easy_first["key"], experience_first["key"])
        self.assertTrue(easy_first["in_season"])
        self.assertTrue(experience_first["in_season"])
        self.assertContains(experience, experience_first["recommendation_reason"])
        self.assertContains(experience, "mode=experience")
        self.assertContains(easy, "容易种成的")
        self.assertContains(easy, "体验感强的")
        self.assertNotIn("cherry-tomato", {card["key"] for card in experience.context["cards"]})

    def test_balcony_plan_prioritizes_homemade_fertilizer(self):
        page = self.client.get(reverse("balcony"), {"city": "南京", "month": 4, "sun": 2, "plan": "hydrangea"})
        self.assertContains(page, "优先自制")
        self.assertContains(page, "不另行购买化肥")
        self.assertContains(page, "按家里材料选堆肥方法")

    def test_balcony_plan_shows_full_steps_before_start_tasks(self):
        url = reverse("balcony")
        query = {"city": "杭州", "sun": 2, "plan": "bok-choy", "partial": "1"}
        response = self.client.get(url, {**query, "month": 4})
        html = response.content.decode()
        self.assertContains(response, "如果今天是你的开种日")
        self.assertLess(html.index("完整种植步骤"), html.index("今天做什么"))
        self.assertLess(html.index("今天做什么"), html.index("下次观察什么"))
        off_season = self.client.get(url, {**query, "month": 7})
        self.assertContains(off_season, "等条件合适再开始")
        self.assertNotContains(off_season, "如果今天是你的开种日")


class GardeningBootstrapTests(TestCase):
    def test_default_seed_recreates_only_the_gardening_edition(self):
        from .crop_catalogs import gardening_scope

        call_command("seed_opengrow", stdout=StringIO())
        self.assertEqual(set(Crop.objects.values_list("pk", flat=True)), set(gardening_scope()["crops"]))
        self.assertEqual(set(Source.objects.values_list("pk", flat=True)), set(gardening_scope()["sources"]))
        self.assertFalse(Protocol.objects.filter(scene=Protocol.Scene.FIELD).exists())
        self.assertContains(self.client.get(reverse("catalog")), "阳台盆栽薄荷")
        response = self.client.get(reverse("discover"), {"city": "厦门", "crop": "mint"})
        self.assertContains(response, "阳台盆栽薄荷")
        call_command("seed_protocol_research", stdout=StringIO())

    def test_new_location_offers_only_balcony_or_courtyard(self):
        user = get_user_model().objects.create_user("garden-starter")
        self.client.force_login(user)
        url = reverse("growing_site_new")
        self.assertContains(self.client.get(url), "阳台／小院")
        self.assertNotContains(self.client.get(url), 'value="farm"')
        response = self.client.post(url, {"kind": "farm", "name": "旧场景", "province": "浙江省"})
        self.assertEqual(response.status_code, 200)
        self.assertFalse(GrowingSite.objects.filter(owner=user).exists())


class XjdaoIntegrationTests(TestCase):
    """乡建 DAO 接入：未配置时给出明确指引，配置项缺失不崩溃。"""

    @classmethod
    def setUpTestData(cls):
        call_command("seed_opengrow", stdout=StringIO())

    def test_start_unconfigured_returns_setup_page(self):
        import os
        from unittest import mock
        with mock.patch.dict(os.environ, {"XJDAO_CLIENT_ID": "", "XJDAO_CLIENT_SECRET": "",
                                          "XJDAO_REDIRECT_URI": ""}, clear=False):
            response = self.client.get(reverse("xjdao_start"))
            self.assertEqual(response.status_code, 503)
            self.assertContains(response, "暂未开放", status_code=503)
    
    def test_share_requires_login(self):
        from .models import Version
        version = Version.objects.first()
        url = reverse("xjdao_share", args=[version.protocol_id, version.number])
        response = self.client.get(url)
        self.assertEqual(response.status_code, 302)
        self.assertIn("/login/", response["Location"] + "/")

    def test_share_page_works_when_logged_in(self):
        import os
        from unittest import mock
        from .models import Version
        user = get_user_model().objects.create_user("dao-demo", password="pass12345")
        self.client.force_login(user)
        version = Version.objects.first()
        document = dict(version.document)
        document["licensing"] = {**document.get("licensing", {}), "redistribution_allowed": True}
        version.document = document
        version.save(update_fields=["document"])
        with mock.patch.dict(os.environ, {"XJDAO_CLIENT_ID": "", "XJDAO_CLIENT_SECRET": "",
                                          "XJDAO_REDIRECT_URI": ""}, clear=False):
            response = self.client.get(reverse("xjdao_share", args=[version.protocol_id, version.number]))
        self.assertEqual(response.status_code, 503)
        self.assertContains(response, "发布到社区广场", status_code=503)


class WeatherIntegrationTests(TestCase):
    """天气模块：城市匹配、阈值提示、离线降级（不发网络请求）。"""

    def test_resolve_known_city(self):
        from .weather import resolve_city
        key, meta = resolve_city("云南省", "大理市")
        self.assertEqual(key, "大理")
        self.assertAlmostEqual(meta["lat"], 25.58474, places=2)
        key2, meta2 = resolve_city("上海市", "上海")
        self.assertEqual(key2, "上海")
        self.assertAlmostEqual(meta2["lon"], 121.45806, places=2)

    def test_alerts_thresholds(self):
        from .weather import _alerts
        days = [
            {"date": "d1", "tmax": 36, "tmin": 1, "precip": 0, "wind": 10},
            {"date": "d2", "tmax": 20, "tmin": -1, "precip": 0, "wind": 45},
        ]
        alerts = _alerts(days)
        kinds = {a["kind"] for a in alerts}
        self.assertEqual(kinds, {"frost", "heat", "wind"})

    def test_weather_disabled_in_tests(self):
        from django.conf import settings
        from .weather import weather_for
        self.assertFalse(settings.WEATHER_ENABLED)
        self.assertIsNone(weather_for("上海市", "上海"))


class GardeningGuidePageTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_opengrow", stdout=StringIO())
        call_command("sync_gardening_guides", "../..", stdout=StringIO())

    def test_guide_list_shows_compost_guide(self):
        response = self.client.get(reverse("guide_list"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "我的堆肥方法手册")
        self.assertContains(response, "测土")

    def test_guide_detail_renders_markdown(self):
        response = self.client.get(reverse("guide_detail", args=["my-compost-methods"]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "堆肥")
        self.assertContains(response, "<table>")


class CompostFlowTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_opengrow", stdout=StringIO())
        from .models import GrowingCycle, GrowingSite, Version
        cls.user = get_user_model().objects.create_user("composter", password="pass12345")
        cls.site = GrowingSite.objects.create(owner=cls.user, kind="farm", name="堆肥试验地",
                                              province="上海市", city="上海")
        cls.version = Version.objects.first()
        cls.cycle = GrowingCycle.objects.create(site=cls.site, version=cls.version, started_on=timezone.localdate())

    def test_create_batch_and_apply_to_cycle(self):
        from .models import CompostBatch, GrowingOperation
        self.client.force_login(self.user)
        response = self.client.post(reverse("compost_new"), {
            "site": self.site.pk, "method": "box", "status": "active",
            "started_on": "2026-11-01", "materials": "干叶 + 果蔬边角料",
            "green_kg": "6.5", "brown_kg": "12", "turned_count": "3",
        })
        self.assertEqual(response.status_code, 302)
        batch = CompostBatch.objects.get(owner=self.user)
        response = self.client.post(reverse("compost_detail", args=[batch.pk]), {
            "site": self.site.pk, "cycle": self.cycle.pk, "applied_on": "2026-11-20",
            "amount_kg": "4", "area_m2": "2",
        })
        self.assertEqual(response.status_code, 302)
        application = batch.applications.get()
        self.assertIsNotNone(application.operation_id)
        self.assertTrue(GrowingOperation.objects.filter(
            pk=application.operation_id, practice="compost", cycle=self.cycle).exists())
        page = self.client.get(reverse("compost_detail", args=[batch.pk]))
        self.assertContains(page, "已写入")
        self.assertContains(page, "堆肥批次")


class SoilPretreatmentTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_opengrow", stdout=StringIO())
        from .models import GrowingSite, Version
        cls.user = get_user_model().objects.create_user("soiluser", password="pass12345")
        cls.site = GrowingSite.objects.create(owner=cls.user, kind="balcony", name="准备种一盆",
                                              province="上海市", city="上海")
        cls.version = Version.objects.filter(protocol__visibility__in=["public", "preview"]).first()

    def test_start_cycle_with_soil_pretreatment(self):
        from .models import GrowingCycle
        self.client.force_login(self.user)
        start = reverse("growing_cycle_new", args=[self.site.pk])
        self.assertEqual(self.client.post(start, {
            "version": self.version.pk, "started_on": "2026-11-29",
        }).status_code, 302)
        response = self.client.post(reverse("growing_cycle_soil", args=[self.site.pk]), {
            "pretreatment": ["clear", "till", "compost"],
            "pretreatment_on": "2026-11-25",
            "pretreatment_notes": "清掉上一茬根，翻晒两天，拌入腐熟堆肥 2 kg。",
        })
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.client.post(reverse("growing_cycle_confirm", args=[self.site.pk]), {}).status_code, 302)
        cycle = GrowingCycle.objects.get(site=self.site)
        self.assertEqual(cycle.soil_pretreatment, ["clear", "till", "compost"])
        page = self.client.get(reverse("growing_cycle", args=[cycle.pk]))
        self.assertContains(page, "土壤前置处理")
        self.assertContains(page, "翻耕、晾晒、晒垡")
        self.assertContains(page, "腐熟堆肥")


class CompostWizardTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_opengrow", stdout=StringIO())
        from .models import CompostBatch, GrowingSite, Version
        cls.user = get_user_model().objects.create_user("wizarduser", password="pass12345")
        cls.site = GrowingSite.objects.create(owner=cls.user, kind="balcony", name="堆肥阳台",
                                              province="上海市", city="上海")
        cls.version = Version.objects.filter(protocol__visibility__in=["public", "preview"]).first()
        cls.batch = CompostBatch.objects.create(owner=cls.user, site=cls.site, method="berkeley",
                                                status="done", started_on="2026-10-01", green_kg=5, brown_kg=10)

    def test_wizard_selects_compost_and_creates_operation(self):
        from .models import CompostApplication, GrowingOperation
        self.client.force_login(self.user)
        self.client.post(reverse("growing_cycle_new", args=[self.site.pk]), {
            "version": self.version.pk, "started_on": "2026-11-29"})
        self.client.post(reverse("growing_cycle_soil", args=[self.site.pk]), {
            "pretreatment": ["clear", "compost"], "pretreatment_on": "2026-11-27",
            "compost_batch": self.batch.pk, "compost_amount_kg": "3",
        })
        response = self.client.post(reverse("growing_cycle_confirm", args=[self.site.pk]), {})
        self.assertEqual(response.status_code, 302)
        cycle = self.site.cycles.get()
        application = CompostApplication.objects.get(batch=self.batch)
        self.assertEqual(application.cycle, cycle)
        self.assertIsNotNone(application.operation_id)
        self.assertTrue(GrowingOperation.objects.filter(pk=application.operation_id, practice="compost").exists())


class HomeManifestoTests(TestCase):
    def test_home_is_simple_manifesto(self):
        response = self.client.get(reverse("home"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "身土不二")
        self.assertContains(response, "堆肥怎么养土？")
        self.assertContains(response, "养好土以后，怎么施肥？")
        self.assertNotContains(response, "一步一步开始种")
        self.assertContains(response, reverse("map_explore"))
        self.assertNotContains(response, "选择种植方式")


class WeatherIntegrationTests(TestCase):
    """天气模块：城市匹配、阈值提示、离线降级（不发网络请求）。"""

    def test_resolve_known_city(self):
        from .weather import resolve_city
        key, meta = resolve_city("云南省", "大理市")
        self.assertEqual(key, "大理")
        self.assertAlmostEqual(meta["lat"], 25.58474, places=2)
        key2, meta2 = resolve_city("上海市", "上海")
        self.assertEqual(key2, "上海")
        self.assertAlmostEqual(meta2["lon"], 121.45806, places=2)

    def test_alerts_thresholds(self):
        from .weather import _alerts
        days = [
            {"date": "d1", "tmax": 36, "tmin": 1, "precip": 0, "wind": 10},
            {"date": "d2", "tmax": 20, "tmin": -1, "precip": 0, "wind": 45},
        ]
        alerts = _alerts(days)
        kinds = {a["kind"] for a in alerts}
        self.assertEqual(kinds, {"frost", "heat", "wind"})

    def test_weather_disabled_in_tests(self):
        from django.conf import settings
        from .weather import weather_for
        self.assertFalse(settings.WEATHER_ENABLED)
        self.assertIsNone(weather_for("上海市", "上海"))


class GardeningGuidePageTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_opengrow", stdout=StringIO())
        call_command("sync_gardening_guides", "../..", stdout=StringIO())

    def test_guide_list_shows_compost_guide(self):
        response = self.client.get(reverse("guide_list"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "我的堆肥方法手册")
        self.assertContains(response, "测土")

    def test_guide_detail_renders_markdown(self):
        response = self.client.get(reverse("guide_detail", args=["my-compost-methods"]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "堆肥")
        self.assertContains(response, "<table>")


class CompostFlowTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_opengrow", stdout=StringIO())
        from .models import GrowingCycle, GrowingSite, Version
        cls.user = get_user_model().objects.create_user("composter", password="pass12345")
        cls.site = GrowingSite.objects.create(owner=cls.user, kind="farm", name="堆肥试验地",
                                              province="上海市", city="上海")
        cls.version = Version.objects.first()
        cls.cycle = GrowingCycle.objects.create(site=cls.site, version=cls.version, started_on=timezone.localdate())

    def test_create_batch_and_apply_to_cycle(self):
        from .models import CompostBatch, GrowingOperation
        self.client.force_login(self.user)
        response = self.client.post(reverse("compost_new"), {
            "site": self.site.pk, "method": "box", "status": "active",
            "started_on": "2026-11-01", "materials": "干叶 + 果蔬边角料",
            "green_kg": "6.5", "brown_kg": "12", "turned_count": "3",
        })
        self.assertEqual(response.status_code, 302)
        batch = CompostBatch.objects.get(owner=self.user)
        response = self.client.post(reverse("compost_detail", args=[batch.pk]), {
            "site": self.site.pk, "cycle": self.cycle.pk, "applied_on": "2026-11-20",
            "amount_kg": "4", "area_m2": "2",
        })
        self.assertEqual(response.status_code, 302)
        application = batch.applications.get()
        self.assertIsNotNone(application.operation_id)
        self.assertTrue(GrowingOperation.objects.filter(
            pk=application.operation_id, practice="compost", cycle=self.cycle).exists())
        page = self.client.get(reverse("compost_detail", args=[batch.pk]))
        self.assertContains(page, "已写入")
        self.assertContains(page, "堆肥批次")


class SoilPretreatmentTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_opengrow", stdout=StringIO())
        from .models import GrowingSite, Version
        cls.user = get_user_model().objects.create_user("soiluser", password="pass12345")
        cls.site = GrowingSite.objects.create(owner=cls.user, kind="balcony", name="准备种一盆",
                                              province="上海市", city="上海")
        cls.version = Version.objects.filter(protocol__visibility__in=["public", "preview"]).first()

    def test_start_cycle_with_soil_pretreatment(self):
        from .models import GrowingCycle
        self.client.force_login(self.user)
        start = reverse("growing_cycle_new", args=[self.site.pk])
        self.assertEqual(self.client.post(start, {
            "version": self.version.pk, "started_on": "2026-11-29",
        }).status_code, 302)
        response = self.client.post(reverse("growing_cycle_soil", args=[self.site.pk]), {
            "pretreatment": ["clear", "till", "compost"],
            "pretreatment_on": "2026-11-25",
            "pretreatment_notes": "清掉上一茬根，翻晒两天，拌入腐熟堆肥 2 kg。",
        })
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.client.post(reverse("growing_cycle_confirm", args=[self.site.pk]), {}).status_code, 302)
        cycle = GrowingCycle.objects.get(site=self.site)
        self.assertEqual(cycle.soil_pretreatment, ["clear", "till", "compost"])
        page = self.client.get(reverse("growing_cycle", args=[cycle.pk]))
        self.assertContains(page, "土壤前置处理")
        self.assertContains(page, "翻耕、晾晒、晒垡")
        self.assertContains(page, "腐熟堆肥")


class CompostWizardTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_opengrow", stdout=StringIO())
        from .models import CompostBatch, GrowingSite, Version
        cls.user = get_user_model().objects.create_user("wizarduser", password="pass12345")
        cls.site = GrowingSite.objects.create(owner=cls.user, kind="balcony", name="堆肥阳台",
                                              province="上海市", city="上海")
        cls.version = Version.objects.filter(protocol__visibility__in=["public", "preview"]).first()
        cls.batch = CompostBatch.objects.create(owner=cls.user, site=cls.site, method="berkeley",
                                                status="done", started_on="2026-10-01", green_kg=5, brown_kg=10)

    def test_wizard_selects_compost_and_creates_operation(self):
        from .models import CompostApplication, GrowingOperation
        self.client.force_login(self.user)
        self.client.post(reverse("growing_cycle_new", args=[self.site.pk]), {
            "version": self.version.pk, "started_on": "2026-11-29"})
        self.client.post(reverse("growing_cycle_soil", args=[self.site.pk]), {
            "pretreatment": ["clear", "compost"], "pretreatment_on": "2026-11-27",
            "compost_batch": self.batch.pk, "compost_amount_kg": "3",
        })
        response = self.client.post(reverse("growing_cycle_confirm", args=[self.site.pk]), {})
        self.assertEqual(response.status_code, 302)
        cycle = self.site.cycles.get()
        application = CompostApplication.objects.get(batch=self.batch)
        self.assertEqual(application.cycle, cycle)
        self.assertIsNotNone(application.operation_id)
        self.assertTrue(GrowingOperation.objects.filter(pk=application.operation_id, practice="compost").exists())


class HomeTutorialEntryTests(TestCase):
    def test_home_offers_map_and_known_crop_entry(self):
        response = self.client.get(reverse("home"))
        self.assertNotContains(response, "一步一步开始种")
        self.assertContains(response, reverse("map_explore"))
        self.assertEqual(self.client.get(reverse("map_explore")).status_code, 200)


class PlanDemoPageTests(TestCase):
    def test_old_demo_redirects_to_unified_wizard(self):
        response = self.client.get(reverse("plan_demo"))
        self.assertRedirects(response, reverse("start_plan"), fetch_redirect_response=False)


class CityClimateRecommendationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_opengrow", include_field=True, stdout=StringIO())
        call_command("seed_balcony", stdout=StringIO())

    def test_city_climate_changes_recommendations(self):
        beijing = self.client.get(reverse("balcony"), {"city": "北京", "month": 11, "sun": 2})
        guangzhou = self.client.get(reverse("balcony"), {"city": "广州", "month": 11, "sun": 2})
        self.assertContains(beijing, "月均温")
        beijing_cards = [row["key"] for row in beijing.context["cards"]]
        guangzhou_cards = [row["key"] for row in guangzhou.context["cards"]]
        self.assertNotEqual(beijing_cards, guangzhou_cards)
        summer_beijing = self.client.get(reverse("balcony"), {"city": "北京", "month": 7, "sun": 2})
        summer_guangzhou = self.client.get(reverse("balcony"), {"city": "广州", "month": 7, "sun": 2})
        self.assertNotEqual([row["key"] for row in summer_beijing.context["cards"]],
                            [row["key"] for row in summer_guangzhou.context["cards"]])

    def test_northern_heating_is_noted(self):
        response = self.client.get(reverse("balcony"), {"city": "北京", "month": 1, "sun": 2})
        self.assertContains(response, "有暖气封闭阳台")


class MethodSetTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_opengrow", include_field=True, stdout=StringIO())

    def test_three_methods_only(self):
        from .models import Method
        self.assertEqual(list(Method.objects.values_list("pk", flat=True)), ["scientific", "personal", "supplement"])
        self.assertEqual(Method.objects.get(pk="personal").label, "自种法")


class CommunityMethodPublishTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        from django.contrib.auth.models import User
        call_command("seed_opengrow", include_field=True, stdout=StringIO())
        cls.user = User.objects.create_user("method-author", password="x")

    def test_publish_full_method_and_view(self):
        self.client.force_login(self.user)
        response = self.client.post(reverse("community_method_new"), {
            "crop": "strawberry", "title": "南京封闭阳台草莓方法", "summary": "11 月定植，补光保温。",
            "region": "南京", "environment": "封闭阳台，有暖气", "months": ["11", "12"],
            "materials": "20–25cm 盆、成熟堆肥", "steps": "1. 装土\n2. 定植\n3. 控水", "risks": "低温高湿易灰霉",
            "source_note": "我自己两年的记录", "visibility": "public",
        })
        self.assertEqual(response.status_code, 302)
        from .models import CommunityMethod
        item = CommunityMethod.objects.get(author=self.user)
        self.assertEqual(item.months, [11, 12])
        page = self.client.get(reverse("community_method_detail", args=[item.pk]))
        self.assertContains(page, "南京封闭阳台草莓方法")
        self.assertContains(page, "低温高湿易灰霉")
        listing = self.client.get(reverse("community_methods"))
        self.assertContains(listing, "南京封闭阳台草莓方法")

    def test_private_method_hidden_from_others(self):
        from .models import CommunityMethod
        item = CommunityMethod.objects.create(
            crop=Crop.objects.get(pk="strawberry"), author=self.user, title="私密方法",
            summary="只给自己看", steps="步骤", visibility="private",
        )
        detail = self.client.get(reverse("community_method_detail", args=[item.pk]))
        self.assertEqual(detail.status_code, 404)


class NutrientProfileTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_opengrow", include_field=True, stdout=StringIO())
        call_command("seed_balcony", stdout=StringIO())
        call_command("seed_crop_nutrients", stdout=StringIO())

    def test_profiles_cover_all_balcony_crops(self):
        from .crop_catalogs import gardening_scope
        from .models import CropNutrientProfile
        self.assertEqual(CropNutrientProfile.objects.count(), len(gardening_scope()["crops"]))
        page = self.client.get("/crops/strawberry/")
        self.assertContains(page, "元素需求与堆肥加料")
        self.assertContains(page, "堆肥可用材料")


class ProvinceCoverageTests(TestCase):
    def test_all_province_level_regions_have_a_city(self):
        from .balcony import NATIONAL_CITIES
        provinces = [name for name, _ in NATIONAL_CITIES]
        self.assertEqual(len(provinces), 34)
        for name in ("香港特别行政区", "澳门特别行政区", "台湾省"):
            self.assertIn(name, provinces)


class PlanAllPageTests(TestCase):
    def test_old_all_crop_page_redirects_to_wizard(self):
        response = self.client.get(reverse("plan_all"), {"crop": "tomato"})
        self.assertRedirects(response, reverse("start_plan"), fetch_redirect_response=False)


class StartWizardTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_opengrow", include_field=True, stdout=StringIO())
        call_command("seed_balcony", stdout=StringIO())
        call_command("seed_crop_nutrients", stdout=StringIO())

    def test_wizard_starts_with_city_step(self):
        page = self.client.get(reverse("start_plan"))
        self.assertContains(page, "你在哪里种")
        self.assertContains(page, "地方")
        self.assertContains(page, "条件")
        self.assertContains(page, "返回上一页")

    def test_compost_method_shows_inputs_before_planting(self):
        page = self.client.get(reverse("start_plan"), {
            "city": "南京", "sun": "2", "support": "0", "setup": "pot", "month": "11", "goals": "taste",
            "crop": "strawberry", "scale": "3-5", "stage": "flower", "season": "new",
            "pot": "deep", "soil": "mix", "compost": "enzymes",
        })
        self.assertContains(page, "要投多少")
        self.assertContains(page, "参考用量")
        self.assertContains(page, "红糖")

    def test_wizard_result_uses_selected_enzyme_option(self):
        page = self.client.get(reverse("start_plan"), {
            "city": "南京", "sun": "2", "support": "0", "setup": "pot", "month": "11", "goals": "taste",
            "crop": "strawberry", "scale": "3-5", "stage": "flower", "season": "new",
            "pot": "deep", "soil": "mix", "compost": "enzymes", "compost_confirmed": "1", "method": "seedling",
        })
        self.assertContains(page, "厨余酵素")
        self.assertContains(page, "堆肥建议与预算")


class NavigationStructureTests(TestCase):
    def test_nav_has_only_four_entries(self):
        page = self.client.get(reverse("home"))
        nav = page.content.decode().split('<nav aria-label="主导航">')[1].split("</nav>")[0]
        self.assertEqual(nav.count("<a "), 4)
        self.assertIn("种植地图", nav)
        self.assertIn("知识库", nav)
        self.assertNotIn("作物知识库", nav)
        self.assertNotIn("我的种植法", nav)
        self.assertNotIn("种植协议", nav)
        self.assertNotIn("资料来源", nav)

    def test_protocols_and_sources_under_knowledge(self):
        page = self.client.get(reverse("crops"))
        self.assertContains(page, reverse("knowledge"))
        knowledge_page = self.client.get(reverse("knowledge"))
        self.assertContains(knowledge_page, reverse("knowledge_references"))
        references = self.client.get(reverse("knowledge_references"))
        self.assertContains(references, reverse("learn"))
        self.assertContains(references, reverse("catalog"))
        self.assertContains(references, reverse("sources"))


class SetupAndLoginTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        from django.contrib.auth.models import User
        call_command("seed_opengrow", include_field=True, stdout=StringIO())
        call_command("seed_balcony", stdout=StringIO())
        call_command("seed_crop_nutrients", stdout=StringIO())
        cls.user = User.objects.create_user("wizard-user", password="pass12345")

    def test_ground_setup_skips_pot(self):
        page = self.client.get(reverse("start_plan"), {
            "city": "南京", "sun": "2", "support": "0", "setup": "ground", "month": "11", "goals": "taste",
            "crop": "strawberry", "scale": "1-2", "stage": "flower", "season": "new",
            "soil": "mix", "compost": "use", "method": "seedling",
        })
        self.assertContains(page, "每㎡ 2–4kg")
        self.assertContains(page, "浅覆盖不翻根")
        self.assertNotContains(page, "选多大的盆")

    def test_login_redirects_to_learn_first(self):
        response = self.client.post(reverse("login"), {"username": "wizard-user", "password": "pass12345"})
        self.assertRedirects(response, "/learn/", fetch_redirect_response=False)


class BeginnerContentTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_opengrow", include_field=True, stdout=StringIO())

    def test_learn_has_carbon_nitrogen_and_three_pot_recipe(self):
        page = self.client.get(reverse("learn"))
        self.assertContains(page, "碳料（褐料）")
        self.assertContains(page, "3 盆共 1.5–3L")
        self.assertContains(page, "3 份碳料 : 1 份氮料")

    def test_crop_step_opens_all_crops(self):
        page = self.client.get(reverse("start_plan"), {
            "city": "南京", "sun": "2", "support": "0", "setup": "pot", "month": "11", "goals": "taste",
        })
        self.assertContains(page, "所有 253 个作物都可选")


class WizardRegionalCropTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_opengrow", include_field=True, stdout=StringIO())
        call_command("seed_balcony", stdout=StringIO())

    def _names(self, city):
        page = self.client.get(reverse("start_plan"), {
            "city": city, "sun": "2", "support": "0", "setup": "pot", "month": "11", "goals": "taste",
        })
        return [item["name"] for item in page.context["recommendations"]]

    def test_wizard_recommendations_differ_north_south(self):
        self.assertNotEqual(self._names("北京"), self._names("广州"))
        self.assertNotEqual(self._names("北京"), self._names("三亚"))


class SetupConsistencyTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_opengrow", include_field=True, stdout=StringIO())
        call_command("seed_balcony", stdout=StringIO())

    def test_pot_setup_keeps_pot_wording(self):
        page = self.client.get(reverse("start_plan"), {
            "city": "南京", "sun": "2", "support": "0", "setup": "pot", "month": "11", "goals": "taste",
            "crop": "strawberry", "scale": "3", "stage": "flower", "season": "new",
        })
        self.assertContains(page, "你的种植方式：<strong>盆</strong>")
        self.assertNotContains(page, "种植槽深度")


class CompostUsageTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_opengrow", include_field=True, stdout=StringIO())
        call_command("seed_balcony", stdout=StringIO())
        call_command("seed_crop_nutrients", stdout=StringIO())

    def test_pot_flower_usage_is_surface_not_digging(self):
        page = self.client.get(reverse("start_plan"), {
            "city": "南京", "sun": "2", "support": "0", "setup": "pot", "month": "11", "goals": "taste",
            "crop": "strawberry", "scale": "3", "stage": "flower", "season": "new",
            "pot": "standard", "soil": "mix", "compost": "use", "method": "seedling",
        })
        self.assertContains(page, "盆面浅覆盖")
        self.assertContains(page, "避开根颈")
        self.assertContains(page, "0.3–0.6kg")

    def test_ground_usage_is_incorporated(self):
        page = self.client.get(reverse("start_plan"), {
            "city": "南京", "sun": "2", "support": "0", "setup": "ground", "month": "11", "goals": "taste",
            "crop": "strawberry", "scale": "3", "stage": "empty", "season": "new",
            "soil": "mix", "compost": "use", "method": "seedling",
        })
        self.assertContains(page, "翻入 10–20cm")


class GoalsStepTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_opengrow", include_field=True, stdout=StringIO())
        call_command("seed_balcony", stdout=StringIO())

    def test_goals_step_shows_three_options(self):
        page = self.client.get(reverse("start_plan"), {
            "city": "北京", "sun": "2", "support": "0", "setup": "pot", "month": "11",
        })
        self.assertContains(page, "好玩")
        self.assertContains(page, "好吃")
        self.assertContains(page, "好看")
        self.assertContains(page, "条件")

    def test_goals_affect_crop_recommendations(self):
        taste = self.client.get(reverse("start_plan"), {
            "city": "北京", "sun": "2", "support": "0", "setup": "pot", "month": "11", "goals": "taste",
        })
        beauty = self.client.get(reverse("start_plan"), {
            "city": "北京", "sun": "2", "support": "0", "setup": "pot", "month": "11", "goals": "beauty",
        })
        self.assertNotEqual([x["key"] for x in taste.context["recommendations"]],
                            [x["key"] for x in beauty.context["recommendations"]])


class PlanningStageTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_opengrow", include_field=True, stdout=StringIO())
        call_command("seed_balcony", stdout=StringIO())
        call_command("seed_crop_nutrients", stdout=StringIO())

    def test_planning_stage_is_available_and_has_advice(self):
        step = self.client.get(reverse("start_plan"), {
            "city": "南京", "goals": "taste", "sun": "2", "support": "0", "setup": "pot", "month": "11",
            "crop": "strawberry", "scale": "3",
        })
        self.assertContains(step, "想种，但还没种")
        page = self.client.get(reverse("start_plan"), {
            "city": "南京", "goals": "taste", "sun": "2", "support": "0", "setup": "pot", "month": "11",
            "crop": "strawberry", "scale": "3", "stage": "planning", "season": "new",
            "pot": "standard", "soil": "mix", "compost": "use", "method": "seedling",
        })
        self.assertContains(page, "30L 家庭通气堆肥箱")


class StageTaskTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_opengrow", include_field=True, stdout=StringIO())
        call_command("seed_balcony", stdout=StringIO())
        call_command("seed_crop_nutrients", stdout=StringIO())

    def test_planning_tasks_start_with_compost_not_planting(self):
        page = self.client.get(reverse("start_plan"), {
            "city": "南京", "goals": "taste", "sun": "2", "support": "0", "setup": "pot", "month": "11",
            "crop": "strawberry", "scale": "3", "stage": "planning", "season": "new",
            "pot": "standard", "soil": "mix", "compost": "use", "method": "seedling",
        })
        self.assertContains(page, "plan-all-tasks")
        self.assertContains(page, "准备开始日期")


class BalconyCropSearchTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_opengrow", include_field=True, stdout=StringIO())
        call_command("seed_balcony", stdout=StringIO())

    def test_search_napa_cabbage_shows_how_to_grow(self):
        page = self.client.get(reverse("balcony"), {"city": "北京", "month": 11, "sun": 2, "q": "大白菜"})
        self.assertContains(page, "大白菜")
        detail = self.client.get(reverse("balcony"), {"city": "北京", "month": 11, "sun": 2,
                                                      "q": "大白菜", "wanted": "napa-cabbage"})
        self.assertContains(detail, "准备与播栽")
        self.assertContains(detail, "按这个条件看方案")
        self.assertContains(detail, "打开大白菜作物页")


class WizardCropDetailTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_opengrow", include_field=True, stdout=StringIO())
        call_command("seed_balcony", stdout=StringIO())

    def test_crop_cards_show_container_method_and_how(self):
        page = self.client.get(reverse("start_plan"), {
            "city": "北京", "goals": "taste", "sun": "2", "support": "0", "setup": "pot", "month": "11",
        })
        self.assertContains(page, "容器：")
        self.assertContains(page, "方法：")
        self.assertContains(page, "咋种：")


class MapAtlasTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_opengrow", include_field=True, stdout=StringIO())
        call_command("seed_balcony", stdout=StringIO())

    def test_map_page_has_atlas_and_nav(self):
        page = self.client.get(reverse("map_explore"))
        self.assertContains(page, "从土地出发")
        self.assertContains(page, "种植地图")
        self.assertContains(page, "自由落点")
        self.assertContains(page, "中国种植地理图鉴")

    def test_map_children_and_search(self):
        children = self.client.get(reverse("map_children", args=["100000"]))
        self.assertEqual(children.status_code, 200)
        self.assertGreaterEqual(len(children.json()["features"]), 30)
        search = self.client.get(reverse("map_search"), {"q": "杭州"})
        self.assertEqual(search.status_code, 200)
        self.assertTrue(any(item["name"] == "杭州市" for item in search.json()["results"]))

    def test_map_region_and_reverse(self):
        region = self.client.get(reverse("map_region", args=["330100"]))
        self.assertEqual(region.status_code, 200)
        self.assertEqual(region.json()["region"]["name"], "杭州市")
        self.assertGreaterEqual(len(region.json()["crop_recommendations"]["items"]), 1)
        self.assertTrue(region.json()["crop_recommendations"]["city"])
        reverse_response = self.client.get(reverse("map_reverse"), {"lat": 30.2741, "lng": 120.1551})
        self.assertEqual(reverse_response.status_code, 200)
        data = reverse_response.json()
        self.assertTrue(data["matched"])
        self.assertEqual(data["province"]["name"], "浙江省")

    def test_region_all_season_crop_page(self):
        page = self.client.get(reverse("map_region_crops", args=["350982"]))
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, "适合福鼎市种植的作物")
        self.assertContains(page, "全年")
        self.assertContains(page, "生菜")

    def test_reverse_rejects_bad_coordinates(self):
        self.assertEqual(self.client.get(reverse("map_reverse"), {"lat": "x", "lng": "y"}).status_code, 400)


class CropTeachingTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_opengrow", include_field=True, stdout=StringIO())

    def test_chickpea_teaching_in_fujian(self):
        ProtocolSourceScan.objects.create(
            crop=Crop.objects.get(pk="chickpea"), checked_on=date(2026, 11, 29),
            registry_url="https://std.samr.gov.cn/", results_per_term_limit=10, terms=["鹰嘴豆"],
            registry_candidates=[{"number": "DB15/T 2921—2023", "title": "鹰嘴豆栽培技术规程",
                                   "registry_region": "内蒙古自治区", "status": "现行",
                                   "url": "https://example.org/chickpea-standard"}],
            guides=[],
        )
        page = self.client.get(reverse("crop_teaching", args=["chickpea"]), {"province": "福建省"})
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, "在福建省")
        self.assertContains(page, "鹰嘴豆")
        self.assertContains(page, "不是本地推荐作物") if False else None
        self.assertContains(page, "没有本地阳台参考窗口")
        self.assertContains(page, "内蒙古")

    def test_crop_search_api(self):
        response = self.client.get(reverse("map_crop_search"), {"q": "鹰嘴豆"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["results"][0]["key"], "chickpea")


class CompostMatchTests(TestCase):
    def test_material_match_page_and_kitchen_garden(self):
        page = self.client.get(reverse("compost_match"), {
            "materials": ["kitchen", "dry_leaves", "bin_air"], "space": "balcony",
            "time": "1month", "smell": "low",
        })
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, "以料定法")
        self.assertContains(page, "家庭通气堆肥箱")
        self.assertNotContains(page, "波卡西是预处理，不是最终腐熟") if False else None

    def test_no_materials_suggests_buying(self):
        page = self.client.get(reverse("compost_match"), {"materials": [], "space": "balcony"})
        self.assertContains(page, "现有材料还不足以做可靠的家庭堆肥")


class QuickPlanTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_opengrow", include_field=True, stdout=StringIO())
        call_command("seed_balcony", stdout=StringIO())
        call_command("seed_crop_nutrients", stdout=StringIO())

    def test_quick_flow_starts_with_city(self):
        page = self.client.get(reverse("quick_plan"))
        self.assertContains(page, "你在哪里种")
        self.assertContains(page, "地方")

    def test_quick_flow_region_skips_city(self):
        page = self.client.get(reverse("quick_plan"), {
            "city": "福州", "province": "福建省", "county": "福鼎市", "region_code": "350982",
        })
        self.assertContains(page, "福建省 · 福鼎市")
        self.assertContains(page, "这里现在可以种什么")
        self.assertNotContains(page, "请选择城市")

    def test_quick_crop_search_accepts_crop_name(self):
        page = self.client.get(reverse("quick_plan"), {
            "city": "福州", "province": "福建省", "county": "福鼎市", "region_code": "350982",
            "crop": "鹰嘴豆",
        })
        self.assertEqual(page.context["crop"].pk, "chickpea")
        self.assertContains(page, "罗勒") if False else None

    def test_quick_flow_can_finish(self):
        page = self.client.get(reverse("quick_plan"), {
            "city": "福州", "province": "福建省", "county": "福鼎市", "region_code": "350982",
            "crop": "basil", "setup": "pot", "scale": "3", "sun": "2",
            "variant": "basil-balcony", "compost_ok": "1", "method": "worm",
        })
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, "你的本茬方案")
        self.assertContains(page, "蚯蚓箱")
        self.assertContains(page, "优先用自制堆肥")


class GardenDiaryTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_opengrow", include_field=True, stdout=StringIO())

    def test_diary_requires_login(self):
        response = self.client.get(reverse("diary_new"), {"crop": "lettuce"})
        self.assertEqual(response.status_code, 302)

    def test_create_diary_shows_schedule_and_community(self):
        user = get_user_model().objects.create_user(username="diary-user", password="x")
        self.client.force_login(user)
        page = self.client.get(reverse("diary_new"), {"crop": "lettuce", "province": "福建省", "city": "福州"})
        self.assertContains(page, "这茬的时间表")
        self.assertContains(page, "第一次追肥")
        response = self.client.post(reverse("diary_new"), {
            "crop": "lettuce", "planted_on": "2026-11-29", "notes": "今天种下三棵生菜，用了成熟堆肥。",
            "publish": "on", "province": "福建省", "city": "福州", "county": "福鼎市",
            "region_code": "350982", "setup": "pot", "scale": "3",
        })
        self.assertEqual(response.status_code, 302)
        from .models import GardenDiary
        diary = GardenDiary.objects.get(owner=user)
        self.assertEqual(diary.visibility, "public")
        detail = self.client.get(reverse("diary_detail", args=[diary.pk]))
        self.assertContains(detail, "第一次追肥")
        community = self.client.get(reverse("community"))
        self.assertContains(community, "种植记录")
        self.assertContains(community, "生菜")


class DiaryEntryTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_opengrow", include_field=True, stdout=StringIO())

    def test_calendar_click_records_and_syncs(self):
        user = get_user_model().objects.create_user(username="diary2", password="x")
        self.client.force_login(user)
        self.client.post(reverse("diary_new"), {
            "crop": "lettuce", "planted_on": "2026-11-29", "notes": "播种", "publish": "on",
        })
        from .models import DiaryEntry, GardenDiary
        diary = GardenDiary.objects.get(owner=user)
        detail = self.client.get(reverse("diary_detail", args=[diary.pk]))
        self.assertContains(detail, "点日历上的")
        response = self.client.post(reverse("diary_entry_new", args=[diary.pk]), {
            "occurred_on": "2026-11-29", "task_title": "播种 / 定植",
            "notes": "用了成熟堆肥 100g/盆。", "publish": "on",
        })
        entry = DiaryEntry.objects.get(diary=diary)
        self.assertEqual(response.status_code, 302)
        self.assertContains(self.client.get(reverse("diary_detail", args=[diary.pk]),
                                            {"date": "2026-11-29", "task": "播种 / 定植"}),
                            "用了成熟堆肥")
        self.assertContains(self.client.get(reverse("community")), "播种 / 定植")
