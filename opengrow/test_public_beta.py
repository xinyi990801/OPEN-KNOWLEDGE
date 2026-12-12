from io import StringIO

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import Client, TestCase
from django.urls import reverse

from .models import AnalyticsEvent, Crop, Feedback, GrowingSite, GuestProfile


class PublicBetaHomeTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_opengrow", stdout=StringIO())

    def test_home_shows_beta_badge_and_one_click(self):
        page = self.client.get(reverse("home"))
        self.assertContains(page, "开放公测")
        self.assertContains(page, "第二届乡建黑客松")
        self.assertContains(page, "一键体验")
        self.assertNotContains(page, "评审体验账号")

    def test_login_has_no_shared_demo_credentials(self):
        page = self.client.get(reverse("login"))
        self.assertNotContains(page, "OpenGrow2026")
        self.assertNotContains(page, "demo")

    def test_public_beta_and_feedback_pages(self):
        self.assertEqual(self.client.get(reverse("public_beta")).status_code, 200)
        self.assertEqual(self.client.get(reverse("feedback")).status_code, 200)
        self.assertEqual(self.client.get(reverse("how_to")).status_code, 200)
        self.assertEqual(self.client.get(reverse("dao_points")).status_code, 302)


class GuestIsolationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_opengrow", stdout=StringIO())

    def _guest(self):
        client = Client()
        response = client.post(reverse("try_now"))
        self.assertRedirects(response, reverse("quick_plan"), fetch_redirect_response=False)
        user = get_user_model().objects.get(pk=client.session["_auth_user_id"])
        return client, user

    def test_one_click_makes_unique_guest_accounts(self):
        client_a, user_a = self._guest()
        client_b, user_b = self._guest()
        self.assertNotEqual(user_a.pk, user_b.pk)
        self.assertTrue(user_a.username.startswith("guest-"))
        self.assertFalse(user_a.has_usable_password())
        self.assertTrue(GuestProfile.objects.filter(user=user_a).exists())
        self.assertTrue(GuestProfile.objects.filter(user=user_b).exists())

    def test_guest_cannot_open_another_guests_site(self):
        client_a, user_a = self._guest()
        client_b, user_b = self._guest()
        site = GrowingSite.objects.create(owner=user_b, kind=GrowingSite.Kind.BALCONY,
                                          name="B 的阳台", province="云南省", city="大理市")
        self.assertEqual(client_a.get(reverse("growing_site", args=[site.pk])).status_code, 404)
        self.assertEqual(client_b.get(reverse("growing_site", args=[site.pk])).status_code, 200)

    def test_demo_sample_sites_are_not_public(self):
        User = get_user_model()
        demo = User.objects.create_user("demo", password="secret123")
        site = GrowingSite.objects.create(owner=demo, kind=GrowingSite.Kind.BALCONY,
                                          name="演示阳台", province="云南省", city="大理市")
        other = get_user_model().objects.create_user("other", password="secret123")
        self.client.force_login(other)
        self.assertEqual(self.client.get(reverse("growing_site", args=[site.pk])).status_code, 404)
        self.assertNotContains(self.client.get(reverse("growing_sites")), "演示阳台")
        self.assertNotContains(self.client.get(reverse("growing_directory")), "示例地块")


class FeedbackAndAnalyticsTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_opengrow", stdout=StringIO())

    def test_anonymous_feedback_requires_no_personal_data(self):
        response = self.client.post(reverse("feedback"), {
            "kind": "correction", "message": "生菜页面的一条水肥说明似乎不适用于夏季。",
            "contact": "", "page_url": "/crops/lettuce/",
        })
        self.assertRedirects(response, reverse("feedback"))
        item = Feedback.objects.get()
        self.assertEqual(item.kind, Feedback.Kind.CORRECTION)
        self.assertEqual(item.contact, "")
        self.assertTrue(AnalyticsEvent.objects.filter(kind=AnalyticsEvent.Kind.FEEDBACK).exists())

    def test_stats_are_staff_or_explicit_permission_only(self):
        from django.contrib.auth.models import Permission
        url = reverse("ops_stats")
        self.assertEqual(self.client.get(url).status_code, 302)
        ordinary = get_user_model().objects.create_user("ordinary", password="secret123")
        self.client.force_login(ordinary)
        self.assertNotEqual(self.client.get(url).status_code, 200)
        ordinary.user_permissions.add(Permission.objects.get(codename="view_ops_stats"))
        self.assertEqual(self.client.get(url).status_code, 200)

    def test_anonymous_page_and_crop_views_are_counted(self):
        self.client.get(reverse("home"))
        crop = Crop.objects.first()
        self.client.get(reverse("crop", args=[crop.pk]))
        self.assertTrue(AnalyticsEvent.objects.filter(kind=AnalyticsEvent.Kind.PAGE_VIEW).exists())
        self.assertTrue(AnalyticsEvent.objects.filter(kind=AnalyticsEvent.Kind.CROP_VIEW, crop_key=crop.pk).exists())
        self.assertTrue(all(not event.visitor_hash == "" for event in AnalyticsEvent.objects.all()))


class DiaryPrivacyTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_opengrow", stdout=StringIO())

    def _user(self, name):
        return get_user_model().objects.create_user(name, password="secret123")

    def test_unpublished_entry_hidden_from_public_diary(self):
        from .models import DiaryEntry, GardenDiary
        owner = self._user("diary-owner")
        viewer = self._user("diary-viewer")
        diary = GardenDiary.objects.create(owner=owner, crop_id="lettuce", planted_on="2026-11-01",
                                           visibility="public")
        DiaryEntry.objects.create(diary=diary, occurred_on="2026-11-02", task_title="浇水",
                                  notes="私密笔记", publish=False)
        self.client.force_login(viewer)
        page = self.client.get(reverse("diary_detail", args=[diary.pk]), {"date": "2026-11-02", "task": "浇水"})
        self.assertNotContains(page, "私密笔记")
        self.client.force_login(owner)
        page = self.client.get(reverse("diary_detail", args=[diary.pk]), {"date": "2026-11-02", "task": "浇水"})
        self.assertContains(page, "私密笔记")

    def test_plan_snapshot_is_private_to_owner(self):
        from .models import GardenDiary
        owner = self._user("snapshot-owner")
        viewer = self._user("snapshot-viewer")
        diary = GardenDiary.objects.create(owner=owner, crop_id="lettuce", planted_on="2026-11-01",
                                           visibility="public",
                                           plan_snapshot={"variant": "我的私房种法", "container": "私房容器",
                                                          "compost": {"title": "私房堆肥"}})
        self.client.force_login(viewer)
        self.assertNotContains(self.client.get(reverse("diary_detail", args=[diary.pk])), "我的私房种法")
        self.client.force_login(owner)
        self.assertContains(self.client.get(reverse("diary_detail", args=[diary.pk])), "我的私房种法")

    def test_private_diary_cannot_publish_entry(self):
        from .models import DiaryEntry, GardenDiary
        owner = self._user("private-owner")
        diary = GardenDiary.objects.create(owner=owner, crop_id="lettuce", planted_on="2026-11-01",
                                           visibility="private")
        self.client.force_login(owner)
        self.client.post(reverse("diary_entry_new", args=[diary.pk]), {
            "occurred_on": "2026-11-02", "task_title": "浇水", "notes": "私密记录", "publish": "on",
        })
        entry = DiaryEntry.objects.get(diary=diary)
        self.assertFalse(entry.publish)


class LocationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_opengrow", stdout=StringIO())

    def test_one_click_preserves_existing_map_choice(self):
        self.client.get(reverse("map_region", args=["532900"]))
        saved = self.client.session.get("quick_location")
        self.assertTrue(saved)
        self.client.post(reverse("try_now"))
        self.assertEqual(self.client.session.get("quick_location"), saved)


class KeepGuestAccountTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_opengrow", stdout=StringIO())

    def test_guest_can_keep_records_with_a_real_login(self):
        from .models import GuestProfile, GrowingSite
        client = Client()
        client.post(reverse("try_now"))
        user = get_user_model().objects.get(pk=client.session["_auth_user_id"])
        site = GrowingSite.objects.create(owner=user, kind=GrowingSite.Kind.BALCONY,
                                          name="保留测试地块", province="云南省", city="大理市")
        response = client.post(reverse("keep_account"), {
            "username": "my-real-garden",
            "password1": "a-strong-test-password-2026",
            "password2": "a-strong-test-password-2026",
        })
        self.assertRedirects(response, reverse("mine"), fetch_redirect_response=False)
        user.refresh_from_db()
        self.assertEqual(user.username, "my-real-garden")
        self.assertTrue(user.check_password("a-strong-test-password-2026"))
        self.assertFalse(GuestProfile.objects.filter(user=user).exists())
        self.assertTrue(GrowingSite.objects.filter(pk=site.pk, owner=user).exists())

    def test_regular_user_cannot_open_keep_account(self):
        user = get_user_model().objects.create_user("regular", password="secret123")
        self.client.force_login(user)
        self.assertRedirects(self.client.get(reverse("keep_account")), reverse("mine"))


class HealthAndDiscoveryTests(TestCase):
    def test_health_checks_database(self):
        response = self.client.get(reverse("health"))
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["ok"])
        self.assertIn("pending_migrations", response.json())

    def test_robots_and_sitemap(self):
        self.assertContains(self.client.get(reverse("robots")), "Sitemap:")
        response = self.client.get(reverse("sitemap"))
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"<urlset", response.content)
        self.assertIn(b"/crops/", response.content)


class PwaAssetsTests(TestCase):
    def test_manifest_and_service_worker(self):
        manifest = self.client.get(reverse("manifest"))
        self.assertEqual(manifest.status_code, 200)
        self.assertEqual(manifest.json()["name"], "知耕 OpenGrow")
        sw = self.client.get(reverse("service_worker"))
        self.assertEqual(sw.status_code, 200)
        self.assertEqual(sw["Service-Worker-Allowed"], "/")
        self.assertIn("opengrow-v1", sw.content.decode())

    def test_offline_page(self):
        response = self.client.get(reverse("offline"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "暂时离线")


class AccountDataTests(TestCase):
    def test_settings_export_and_guest_delete(self):
        from .models import GardenDiary, GuestProfile
        from django.contrib.auth import get_user_model
        self.client.post(reverse("try_now"))
        user = get_user_model().objects.get(pk=self.client.session["_auth_user_id"])
        GardenDiary.objects.create(owner=user, crop_id="lettuce", planted_on="2026-01-01")
        page = self.client.get(reverse("account_settings"))
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, "下载我的数据")
        export = self.client.get(reverse("account_export"))
        self.assertEqual(export.status_code, 200)
        self.assertIn("attachment", export["Content-Disposition"])
        self.assertIn(b'"diaries"', export.content)
        response = self.client.post(reverse("account_delete"), {"confirm": "1"})
        self.assertRedirects(response, reverse("home"))
        user.refresh_from_db()
        self.assertFalse(user.is_active)
        self.assertFalse(GardenDiary.objects.filter(owner=user).exists())
        self.assertFalse(GuestProfile.objects.filter(user=user).exists())

    def test_formal_account_delete_requires_password(self):
        from django.contrib.auth import get_user_model
        user = get_user_model().objects.create_user("formal-delete", password="secret12345")
        self.client.force_login(user)
        response = self.client.post(reverse("account_delete"), {"confirm": "1", "password": "wrong"})
        self.assertRedirects(response, reverse("account_settings"))
        user.refresh_from_db()
        self.assertTrue(user.is_active)


class AccountPasswordTests(TestCase):
    def test_formal_user_can_change_password(self):
        from django.contrib.auth import get_user_model
        user = get_user_model().objects.create_user("password-user", password="old-secret-123")
        self.client.force_login(user)
        self.assertEqual(self.client.get(reverse("account_password")).status_code, 200)
        response = self.client.post(reverse("account_password"), {
            "old_password": "old-secret-123",
            "new_password1": "new-secret-456",
            "new_password2": "new-secret-456",
        })
        self.assertRedirects(response, reverse("account_settings"))
        user.refresh_from_db()
        self.assertTrue(user.check_password("new-secret-456"))
