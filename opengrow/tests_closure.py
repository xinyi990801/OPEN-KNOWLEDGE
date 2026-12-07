from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import CommandError  # noqa: F401  (keep import parity)
from django.test import TestCase
from django.urls import reverse
from io import StringIO

from .closure import VerifyError, diff_documents, verify_version
from .models import ContributorLedger, Evidence, Fork, Issue, Protocol, Version
from .management.commands.seed_opengrow import DEMO_IDS


class ClosureTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_opengrow", include_field=True, stdout=StringIO())
        user_model = get_user_model()
        cls.user = user_model.objects.create_user("grower", password="a long test-only password")
        cls.staff = user_model.objects.create_superuser("staff")
        cls.base = Protocol.objects.get(pk=DEMO_IDS[0]).versions.first()

    def make_personal(self):
        base = self.base
        child = Protocol.objects.create(
            crop=base.protocol.crop, method_id="personal", owner=self.user, parent=base, visibility="private",
        )
        doc = dict(base.document)
        doc["protocol_title"] = "我的生菜方案"
        planting = dict(doc.get("planting") or {})
        planting["planting_density"] = {
            "original_value": "4000", "original_unit": "株/亩",
            "standard_value": None, "standard_unit": "株/亩",
            "min": 4000, "max": 4000, "conditions": None, "notes": None,
        }
        doc["planting"] = planting
        version = Version.objects.create(protocol=child, number=1, document=doc, author=self.user)
        for item in base.evidence.all():
            Evidence.objects.create(version=version, source=item.source, field=item.field, locator=item.locator)
        Fork.objects.create(child=child, parent_version=base, diff_summary={"fields": 1})
        return child, version

    def test_diff_detects_field_change(self):
        child, version = self.make_personal()
        changes = diff_documents(self.base.document, version.document)
        fields = [c["field"] for c in changes]
        self.assertIn("planting.planting_density", fields)

    def test_fork_page_renders(self):
        child, version = self.make_personal()
        self.client.force_login(self.user)
        response = self.client.get(f"/protocols/{child.pk}/diff/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "与来源版本的差异")

    def test_issue_page_requires_login_to_post(self):
        child, version = self.make_personal()
        self.client.force_login(self.user)
        response = self.client.get(f"/protocols/{child.pk}/v1/issues/")
        self.assertEqual(response.status_code, 200)
        response = self.client.post(
            f"/protocols/{child.pk}/v1/issues/",
            {"symptom": "定植后第三周叶片发黄", "stage": "定植后 3 周"},
        )
        self.assertEqual(response.status_code, 302)
        self.assertTrue(Issue.objects.filter(protocol=child).exists())

    def test_verify_requires_evidence(self):
        child, version = self.make_personal()
        with self.assertRaises(VerifyError):
            verify_version(version, self.staff, [])
        url = version.evidence.first().source.url
        verify_version(version, self.staff, [{"url": url, "label": "原文证据"}])
        version.refresh_from_db()
        self.assertIsNotNone(version.verified_at)
        self.assertEqual(version.verified_by_id, self.staff.pk)

    def test_api_fork_records_ledger(self):
        self.client.force_login(self.user)
        response = self.client.post(f"/api/protocols/{self.base.protocol_id}/versions/{self.base.number}/fork")
        self.assertEqual(response.status_code, 201)
        self.assertTrue(ContributorLedger.objects.filter(user=self.user, action="fork").exists())

    def test_api_diff_requires_public_or_owner(self):
        child, version = self.make_personal()
        response = self.client.get(f"/api/protocols/{child.pk}/diff")
        self.assertEqual(response.status_code, 404)
        self.client.force_login(self.user)
        response = self.client.get(f"/api/protocols/{child.pk}/diff")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn("planting", data["groups"])


    def test_public_issue_login_and_private_snapshot_permissions(self):
        child, private_version = self.make_personal()
        issues_url = reverse("issues", args=[self.base.protocol_id, self.base.number])
        response = self.client.post(issues_url, {"symptom": "未登录的观察"})
        self.assertTrue(response.url.startswith(reverse("login") + "?next="))
        self.assertContains(self.client.get(issues_url), reverse("login"))
        base_ref = {"base": f"{child.pk}:{private_version.number}"}
        for route in ("fork_diff", "api_diff"):
            self.assertEqual(self.client.get(reverse(route, args=[self.base.protocol_id]), base_ref).status_code, 404)
        other = get_user_model().objects.create_user("different-grower")
        self.client.force_login(other)
        self.assertEqual(self.client.post(reverse("api_fork", args=[child.pk, private_version.number])).status_code, 404)
        self.assertEqual(self.client.post(reverse("api_issue_create"), {
            "protocol": str(child.pk), "version": private_version.number, "symptom": "未获访问权限的观察",
        }).status_code, 404)
        self.assertFalse(Issue.objects.filter(version=private_version).exists())
