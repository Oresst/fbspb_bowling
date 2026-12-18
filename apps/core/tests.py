import json
import re
from datetime import date
from html import unescape
from pathlib import Path
from unittest.mock import patch

from django.contrib.staticfiles import finders
from django.core.management import call_command
from django.template.loader import render_to_string
from django.test import RequestFactory, SimpleTestCase, TestCase, override_settings
from django.urls import reverse

from apps.tournaments.models import State, Tournament, TournamentType

from .models import Year


class HomeTests(TestCase):
    def test_home(self):
        response = self.client.get(reverse("core:home"))
        self.assertTemplateUsed(response, "core/home.html")
        self.assertNotContains(response, "<style")
        self.assertNotContains(response, " style=")
        self.assertNotContains(response, "base64,")
        for asset in ("logo.png", "icons.svg"):
            self.assertContains(response, f"/static/images/{asset}")
            self.assertIsNotNone(finders.find(f"images/{asset}"))
        self.assertContains(response, "<title>Федерация боулинга Санкт-Петербурга</title>")
        for section in ("Последние новости", "Календарь соревнований", "Рейтинг спортсменов"):
            self.assertContains(response, f"<h2>{section}</h2>")

    @override_settings(SITE_VERSION="2.3.4")
    def test_static_asset_version(self):
        response = self.client.get(reverse("core:home"))
        self.assertContains(response, "/static/css/home.css?version=2.3.4")
        self.assertContains(response, '/static/js/home.js?version=2.3.4')
        self.assertNotContains(response, "<script>")
        base = render_to_string("base.html", request=RequestFactory().get("/"))
        self.assertIn("/static/css/base.css?version=2.3.4", base)
        css = Path(finders.find("css/base.css")).read_text()
        css += Path(finders.find("css/home.css")).read_text()
        for asset in ("fonts/Oswald-Bold.ttf", "images/hero.png", "images/news.png"):
            self.assertIn(f"../{asset}", css)
            self.assertIsNotNone(finders.find(asset))

    @patch("apps.core.views.timezone.localdate", return_value=date(2027, 5, 15))
    def test_calendar_data(self, _today):
        year = Year.objects.create(year=2027)
        other_year = Year.objects.create(year=2026)
        title = 'Кубок "Зима" & <финал>'
        for season, name, state, month in [
            (year, "Осень", State.PUBLISHED, 9),
            (year, title, State.PUBLISHED, 2),
            (year, "Черновик", State.DRAFT, 1),
            (other_year, "Прошлый год", State.PUBLISHED, 4),
        ]:
            Tournament.objects.create(
                year=season, name=name, state=state, venue="Санкт-Петербург",
                starts_on=date(season.year, month, 1), ends_on=date(season.year, month, 2),
                tournament_type=TournamentType.PINS_TOTAL,
            )
        with self.assertNumQueries(1):
            response = self.client.get(reverse("core:home"))
        html = response.content.decode()
        attribute = re.search(r'data-tournaments="([^"]+)"', html)
        self.assertIsNotNone(attribute)
        self.assertEqual(unescape(attribute[1]), response.context["tournament_data"])
        events = json.loads(unescape(attribute[1]))
        self.assertEqual([event["name"] for event in events], [title, "Осень"])
        self.assertEqual(events[0]["starts_on"], "2027-02-01")
        self.assertNotIn("<финал>", html)
        self.assertRegex(html, r'data-month="2027-05"\s+aria-controls="calendar-results"\s+aria-pressed="true"')
        for month in range(1, 13):
            self.assertIn(f'data-month="2027-{month:02}"', html)

    def test_seed_is_repeatable(self):
        call_command("seed_calendar_2026")
        count = Tournament.objects.filter(year__year=2026).count()
        self.assertGreater(count, 1)
        call_command("seed_calendar_2026")
        self.assertEqual(Tournament.objects.count(), count)
        self.assertEqual(Year.objects.count(), 1)

    def test_home_links_to_leadership(self):
        url = reverse("core:leadership")
        self.assertContains(self.client.get(reverse("core:home")), f'href="{url}"')


class LeadershipTests(SimpleTestCase):
    def test_leadership_without_database(self):
        url = reverse("core:leadership")
        response = self.client.get(url)
        self.assertTemplateUsed(response, "base.html")
        self.assertTemplateUsed(response, "core/leadership.html")
        self.assertContains(response, 'aria-current="page"')
        self.assertContains(response, "<article>", count=5)
        self.assertContains(response, 'href="tel:', count=4)
        self.assertContains(response, 'href="mailto:', count=4)
        self.assertContains(response, 'data-value=', count=8)
        self.assertContains(response, "Президиум")
        self.assertNotContains(response, "base64,")
        self.assertNotContains(response, "/static/js/home.js")

    @override_settings(SITE_VERSION="2.3.4")
    def test_assets(self):
        response = self.client.get(reverse("core:leadership"))
        for asset in ("css/base.css", "css/leadership.css", "js/navigation.js", "js/leadership.js"):
            self.assertContains(response, f"/static/{asset}?version=2.3.4")
            self.assertIsNotNone(finders.find(asset))
