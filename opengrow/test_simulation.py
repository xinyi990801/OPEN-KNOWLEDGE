from django.test import TestCase
from django.urls import reverse


class SimulationExperienceTests(TestCase):
    def test_home_lists_six_crops_without_login(self):
        response = self.client.get(reverse("simulation_home"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "生菜")
        self.assertContains(response, "模拟体验")
        self.assertContains(response, "不是真实收成")

    def test_seven_steps_finish_without_creating_real_records(self):
        from .models import GardenDiary, GrowingSite
        response = self.client.get(reverse("simulation_play", args=["lettuce"]))
        self.assertEqual(response.status_code, 200)
        for index in range(7):
            self.assertIn(response.status_code, (200, 302))
            response = self.client.post(reverse("simulation_play", args=["lettuce"]),
                                        {"choice": 0})
            self.assertEqual(response.status_code, 302)
            response = self.client.get(response.url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "这一茬走完了")
        self.assertContains(response, "7 个关键动作")
        self.assertEqual(GardenDiary.objects.count(), 0)
        self.assertEqual(GrowingSite.objects.count(), 0)

    def test_invalid_crop_404(self):
        self.assertEqual(self.client.get("/experience/not-a-crop/").status_code, 404)

    def test_restart(self):
        self.client.get(reverse("simulation_play", args=["basil"]))
        self.client.post(reverse("simulation_play", args=["basil"]), {"choice": 0})
        response = self.client.post(reverse("simulation_play", args=["basil"]), {"restart": 1})
        self.assertEqual(response.status_code, 302)
        page = self.client.get(response.url)
        self.assertContains(page, "第 1 / 7 步")
