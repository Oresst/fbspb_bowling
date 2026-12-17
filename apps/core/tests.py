from pathlib import Path

from django.contrib.staticfiles import finders
from django.template.loader import render_to_string
from django.test import RequestFactory, SimpleTestCase, override_settings
from django.urls import reverse


class HomeTests(SimpleTestCase):
    def test_home_without_database(self):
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

    def test_calendar_is_rendered_in_html(self):
        response = self.client.get(reverse("core:home"))
        html = response.content.decode()
        script = Path(finders.find("js/home.js")).read_text()
        for month in range(1, 13):
            self.assertIn(f'aria-controls="month-{month}"', html)
            self.assertIn(f'id="month-{month}"', html)
        self.assertIn("Пулковский меридиан 1 тур Р1", html)
        self.assertIn("Декабрь · В календаре пока нет соревнований", html)
        self.assertNotIn("<table", script)
        self.assertNotIn("innerHTML", script)


class LeadershipTests(SimpleTestCase):
    def test_leadership_without_database(self):
        url = reverse("core:leadership")
        self.assertContains(self.client.get(reverse("core:home")), f'href="{url}"')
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
