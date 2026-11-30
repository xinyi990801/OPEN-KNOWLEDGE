import json
from pathlib import Path

from django.conf import settings
from django.test import TestCase
from django.urls import reverse

from . import geoatlas
from .crop_art import for_crop, registry


class YardSceneTests(TestCase):
    def test_quick_scene_yard_renders_community_recommendations(self):
        response = self.client.get(reverse("quick_plan"), {
            "city": "福州", "province": "福建省", "scene": "yard",
        })
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["scene"], "yard")
        self.assertTrue(response.context["recommendation_groups"])
        self.assertEqual(response.context["recommendation_groups"][0]["label"], "小院/社区推荐（室外）")
        self.assertContains(response, "家庭小院适合种什么")
        self.assertContains(response, "阳台推荐")

    def test_quick_scene_defaults_to_balcony(self):
        response = self.client.get(reverse("quick_plan"), {"city": "福州", "province": "福建省"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["scene"], "balcony")
        self.assertContains(response, "当季种植参考")

    def test_map_payload_contains_yard_recommendations(self):
        payload = geoatlas.region_payload("140000")
        self.assertIsNotNone(payload)
        yard = payload["yard_crop_recommendations"]
        self.assertEqual(yard["city"], "太原")
        # The test database may have no seeded crops; the API must still expose the key.
        self.assertIn("items", yard)
        self.assertTrue(all("key" in item and "name" in item for item in yard["items"]))


class CropArtRegistryTests(TestCase):
    def test_registry_covers_all_crops_and_illustrated_files_exist(self):
        rows = registry()
        self.assertEqual(len(rows), 253)
        for row in rows.values():
            if row.get("status") == "illustrated_draft":
                self.assertTrue(row.get("asset"), row["key"])
                self.assertTrue((settings.BASE_DIR / "opengrow/static" / row["asset"]).is_file(), row["key"])
            else:
                self.assertIsNone(row.get("asset"), row["key"])

    def test_verified_hibiscus_names(self):
        expected = {
            "hibiscus": "Hibiscus rosa-sinensis",
            "chinese-hibiscus": "Hibiscus syriacus",
            "sunflower-tree": "Hibiscus mutabilis",
        }
        for key, name in expected.items():
            self.assertEqual(for_crop(key)["botanical_source"], name)
