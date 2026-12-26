import json
import re
from datetime import date
from html import unescape
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.contrib.staticfiles import finders
from django.core.management import call_command
from django.template.loader import render_to_string
from django.test import RequestFactory, SimpleTestCase, TestCase, override_settings
from django.urls import reverse

from apps.tournaments.models import Calendar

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
        self.assertContains(response, '/static/images/logo.png?version=2.3.4')
        self.assertContains(response, '/static/images/icons.svg?version=2.3.4#arrow')
        self.assertNotContains(response, "<script>")
        base = render_to_string("base.html", request=RequestFactory().get("/"))
        self.assertIn("/static/css/base.css?version=2.3.4", base)
        css = Path(finders.find("css/base.css")).read_text()
        css += Path(finders.find("css/home.css")).read_text()
        for asset in ("fonts/Oswald-Bold.ttf", "images/hero-venom.jpg", "images/news.png"):
            self.assertIn(f"../{asset}", css)
            self.assertIsNotNone(finders.find(asset))

    @patch("apps.core.views.timezone.localdate", return_value=date(2027, 5, 15))
    def test_calendar_data(self, _today):
        year = Year.objects.create(year=2027)
        other_year = Year.objects.create(year=2026)
        title = 'Кубок "Зима" & <финал>'
        for season, name, month in [
            (year, "Осень", 9),
            (year, title, 2),
            (other_year, "Прошлый год", 4),
        ]:
            Calendar.objects.create(
                year=season, name=name, venue="Санкт-Петербург",
                starts_on=date(season.year, month, 1), ends_on=date(season.year, month, 2),
            )
        with self.assertNumQueries(3):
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
        count = Calendar.objects.filter(year__year=2026).count()
        self.assertEqual(count, 44)
        self.assertEqual(Calendar.objects.filter(venue="Санкт-Петербург").count(), 32)
        self.assertEqual(Calendar.objects.get(name="Кубок России").venue, "Ростов-на-Дону")
        self.assertEqual(Calendar.objects.get(starts_on=date(2026, 11, 30)).ends_on, date(2026, 12, 1))
        call_command("seed_calendar_2026")
        self.assertEqual(Calendar.objects.count(), count)
        self.assertEqual(Year.objects.count(), 1)

    def test_home_links_to_leadership(self):
        url = reverse("core:leadership")
        self.assertContains(self.client.get(reverse("core:home")), f'href="{url}"')


class GoalsTests(SimpleTestCase):
    @override_settings(SITE_VERSION="2.3.4")
    def test_goals_without_database(self):
        response = self.client.get(reverse("core:goals"))
        self.assertTemplateUsed(response, "core/goals.html")
        self.assertContains(response, '<h1>Цели и задачи</h1>')
        self.assertContains(response, '<article>', count=6)
        self.assertContains(response, 'С 1998 года')
        self.assertContains(response, 'href="/goals/" aria-current="page"')
        self.assertContains(response, 'href="/calendar/"', count=2)
        self.assertContains(response, '/static/css/goals.css?version=2.3.4')
        self.assertNotContains(response, 'fbspb.pdf')
        self.assertNotContains(response, 'Устав федерации')
        for asset in ("css/goals.css", "images/goals.svg", "images/hero.png"):
            self.assertIsNotNone(finders.find(asset))

    def test_federation_menu_links_to_goals(self):
        response = self.client.get(reverse("core:leadership"))
        self.assertContains(response, '<a href="/goals/">Цели и задачи</a>')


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
        for asset in ("css/base.css", "css/leadership.css", "js/navigation.js", "js/copy-contact.js"):
            self.assertContains(response, f"/static/{asset}?version=2.3.4")
            self.assertIsNotNone(finders.find(asset))


class ContactsTests(SimpleTestCase):
    def test_contacts_without_database(self):
        response = self.client.get(reverse("core:contacts"))
        self.assertTemplateUsed(response, "core/contacts.html")
        self.assertTemplateUsed(response, "base.html")
        self.assertContains(response, 'href="tel:+79219364627"')
        self.assertContains(response, 'href="mailto:fbspb.reg@gmail.com"')
        self.assertContains(response, 'data-value="+79219364627"')
        self.assertContains(response, 'data-value="fbspb.reg@gmail.com"')
        self.assertContains(response, 'href="https://vk.com/fbpiter"', count=3)
        self.assertContains(response, 'href="https://vk.com/bowling_student"')
        self.assertContains(response, 'href="https://www.youtube.com/channel/UCJFdDmkmpM81jgTCgCDGUwQ"', count=3)
        self.assertContains(response, 'href="/contacts/" aria-current="page"')
        self.assertNotContains(response, "base64,")

    @override_settings(SITE_VERSION="2.3.4")
    def test_contacts_assets_and_links(self):
        response = self.client.get(reverse("core:contacts"))
        for asset in ("css/contacts.css", "js/copy-contact.js"):
            self.assertContains(response, f"/static/{asset}?version=2.3.4")
            self.assertIsNotNone(finders.find(asset))
        leadership = self.client.get(reverse("core:leadership"))
        self.assertContains(leadership, 'href="/contacts/"', count=2)


class CookieNoticeTests(SimpleTestCase):
    @override_settings(SITE_VERSION="2.3.4")
    def test_notice_and_footer_link_on_public_pages(self):
        for page in ("core:contacts", "core:goals"):
            with self.subTest(page=page):
                response = self.client.get(reverse(page))
                self.assertContains(response, 'class="cookie-notice"', count=1)
                self.assertContains(response, 'href="/cookies/"', count=2)
                self.assertContains(response, '/static/js/cookie-notice.js?version=2.3.4')
                self.assertFalse(response.cookies)
        self.assertIsNotNone(finders.find("js/cookie-notice.js"))

    def test_cookie_details_accessible_without_notice_or_database(self):
        response = self.client.get(reverse("core:cookies"))
        self.assertTemplateUsed(response, "core/cookies.html")
        self.assertNotContains(response, 'class="cookie-notice"')
        self.assertNotContains(response, "cookie-notice.js")
        for name in ("sessionid", "csrftoken", "messages", "fbspb.cookieNotice"):
            self.assertContains(response, name)
        self.assertFalse(response.cookies)
        self.assertIsNotNone(finders.find("css/cookies.css"))


class PaymentTests(SimpleTestCase):
    @override_settings(SITE_VERSION="2.3.4")
    def test_payment_codes_and_navigation(self):
        response = self.client.get(reverse("core:payment"))
        self.assertTemplateUsed(response, "core/payment.html")
        self.assertContains(response, 'href="/payment/" aria-current="page"')
        self.assertContains(response, "/static/css/payment.css?version=2.3.4")
        self.assertContains(response, "750 ₽")
        self.assertContains(response, "2 250 ₽")
        self.assertContains(response, "Игровая лицензия <span>2026</span>")
        self.assertNotContains(response, "2025")
        self.assertNotContains(response, 'class="warning"')
        for filename in ("qr-membership.png", "qr-license-2026.png"):
            self.assertIsNotNone(finders.find(f"images/{filename}"))
            self.assertContains(response, f'/static/images/{filename}?version=2.3.4" download')


class StaticImageTests(SimpleTestCase):
    def test_collectstatic_refreshes_image_version_in_unchanged_css(self):
        with TemporaryDirectory() as root, override_settings(STATIC_ROOT=root):
            for version in ("2.3.4", "2.3.5"):
                with override_settings(SITE_VERSION=version):
                    call_command("collectstatic", interactive=False, verbosity=0)
                css = Path(root, "css/news.css").read_text()
                for image in ("news.png", "results.png"):
                    self.assertIn(f'url("../images/{image}?version={version}")', css)
                results = Path(root, "css/results.css").read_text()
                self.assertIn(f"url(../images/results.png?version={version})", results)
