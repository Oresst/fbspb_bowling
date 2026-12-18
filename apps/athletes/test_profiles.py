from django.test import SimpleTestCase
from django.urls import reverse

from .profiles import get_profile
from .statistics import ARCHIVE, archive_rows


class ProfileTests(SimpleTestCase):
    def test_example_profile_and_season_selection(self):
        url = reverse("core:profile", args=[55])
        response = self.client.get(url, {"year": "2026"})
        self.assertContains(response, "Максим Панасенко")
        self.assertNotContains(response, "Финал А")
        self.assertEqual(len(response.context["results"]), 10)
        self.assertEqual(response.context["stats"]["total"], 13181)
        self.assertEqual(response.context["stats"]["games"], 70)
        previous = self.client.get(url, {"year": "2024"})
        self.assertEqual(len(previous.context["results"]), 7)
        self.assertContains(previous, '/statistic/?year=2024')
        self.assertEqual(self.client.get(url, {"year": "invalid"}).context["year"], 2026)
        self.assertEqual(self.client.get(reverse("core:profile", args=[999999])).status_code, 404)

    def test_all_archive_profiles_match_statistics(self):
        for path in ARCHIVE.glob("*.json"):
            for rows in archive_rows(int(path.stem)).values():
                for row in rows:
                    profile = get_profile(row["athlete_id"], path.stem, True)
                    self.assertEqual(profile["year"], int(path.stem))
                    for key in ("name", "best", "worst", "total", "games", "average"):
                        self.assertEqual(profile["stats"][key], row[key])
                    for event in profile["results"]:
                        self.assertGreater(event.get("points", event.get("total")), 0)
