import json
import re
from datetime import date
from html import unescape

from django.test import TestCase
from django.urls import reverse

from apps.core.models import Year
from .models import Tournament, TournamentType


class ResultsPageTests(TestCase):
    def setUp(self):
        self.url = reverse("core:results")

    def read_results(self, response):
        attribute = re.search(r'data-results="([^"]*)"', response.content.decode())
        self.assertIsNotNone(attribute)
        return json.loads(unescape(attribute[1]))

    def test_navigation_and_default_year(self):
        self.assertContains(self.client.get(reverse("core:home")), f'href="{self.url}"', count=2)
        response = self.client.get(self.url)
        self.assertTemplateUsed(response, "tournaments/results.html")
        self.assertEqual(response.context["seasons"], [2026, 2025, 2024, 2023, 2022])
        self.assertEqual(response.context["year"], 2026)
        self.assertContains(response, 'href="/results/?year=2025"')
        for invalid in ("unknown", "2000", "../2023"):
            self.assertEqual(self.client.get(self.url, {"year": invalid}).context["year"], 2026)

    def test_yearly_files(self):
        for year, count in [(2026, 22), (2025, 21), (2024, 23), (2023, 21), (2022, 17)]:
            with self.subTest(year=year), self.assertNumQueries(1):
                response = self.client.get(self.url, {"year": year})
                results = self.read_results(response)
                self.assertEqual(len(results), count)
                self.assertEqual({date.fromisoformat(row["ends_on"]).year for row in results}, {year})
                self.assertEqual(sum(row["file_url"].endswith(".xls") for row in results), int(year == 2023))
                self.assertEqual(sum(bool(row["news_url"]) for row in results), 10 if year == 2026 else 0)

    def test_uploaded_results_replace_only_their_season(self):
        season = Year.objects.create(year=2025)
        details = {
            "year": season,
            "venue": "СПб",
            "tournament_type": TournamentType.PINS_TOTAL,
            "starts_on": date(2025, 12, 31),
        }
        Tournament.objects.create(**details, name="Без файла", ends_on=date(2025, 12, 31))
        tournament = Tournament.objects.create(
            **details, name='Кубок "<финал>" & СПб', ends_on=date(2026, 1, 1),
            pdf_key="2025/protocols/cup.pdf", pdf_filename="Кубок.pdf",
        )
        with self.assertNumQueries(2):
            response = self.client.get(self.url, {"year": 2026})
        self.assertNotContains(response, "<финал>")
        self.assertEqual(self.read_results(response), [{
            "name": tournament.name,
            "number": 1,
            "ends_on": "2026-01-01",
            "file_url": tournament.pdf_key.url,
            "news_url": None,
        }])
        self.assertEqual(len(self.read_results(self.client.get(self.url, {"year": 2025}))), 21)
