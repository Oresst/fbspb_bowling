from django.contrib.auth.models import Permission, User
from django.test import TestCase
from django.urls import reverse

from apps.athletes.models import Athlete
from apps.core.models import Year
from .models import Division, Member, Tournament


class AdminTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_superuser(username="test-admin")
        cls.year = Year.objects.create(year=2026)
        cls.event = Tournament.objects.create(
            year=cls.year, name="Кубок", tournament_type="pins_total",
            starts_on="2026-01-01", ends_on="2026-01-02", venue="СПб",
        )

    def setUp(self):
        self.client.force_login(self.user)

    def section(self, name):
        return reverse("admin:tournament_results", args=[self.event.pk, name])

    def test_admin_pages(self):
        for key in ("core_year", "athletes_athlete", "athletes_rating", "documents_document",
                    "news_news", "tournaments_tournament", "tournaments_member"):
            for action in ("changelist", "add"):
                with self.subTest(key=key, action=action):
                    self.assertEqual(self.client.get(reverse(f"admin:{key}_{action}")).status_code, 200)
        response = self.client.get(reverse("admin:tournaments_tournament_change", args=[self.event.pk]))
        self.assertContains(response, "Зачёты и результаты")
        self.assertContains(response, '<select name="tournament_type"')

    def test_results(self):
        division = {"div": "men", "position": 1, "title": "Мужчины", "team_size": 1}
        url = self.section("division")
        self.assertRedirects(self.client.post(url, division), url)
        token = self.client.get(url).context["entries"][0][0]
        edit = url + "?edit=" + token
        self.assertRedirects(self.client.post(edit, dict(division, title="Мужской зачёт")), url)
        self.assertEqual(Division.objects.get().title, "Мужской зачёт")
        member = Member.objects.create(
            tournament=self.event, div="men", slot=1, result_no=1,
            sportsman=Athlete.objects.create(name="Иванов Иван", gender="male"),
        )
        stage = dict(stage_code="total", div="men")
        for section, data in [
            ("stage", dict(div="men", code="total", title="Финал", position=1)),
            ("stageresult", dict(stage, result_no=1, carry_pins=0, status="played")),
            ("game", dict(stage, member=member.pk, result_no=1, pins=200, game_no=1, block_no=1, bonus=0)),
            ("personalresult", dict(stage, member=member.pk, place=1)),
            ("teamround", dict(stage, result_no=1, round_no=1, pins_1=200, pins_2=190)),
        ]:
            with self.subTest(section=section):
                url = self.section(section)
                response = self.client.post(url, data)
                if response.status_code == 200:
                    self.fail(response.context["form"].errors.as_text())
                self.assertRedirects(response, url)
                self.assertEqual(len(self.client.get(url).context["entries"]), 1)
        self.assertEqual(self.client.post(edit, {"action": "delete"}).status_code, 200)
        self.assertTrue(Division.objects.exists())

    def test_read_only(self):
        user = User.objects.create_user("observer", is_staff=True)
        user.user_permissions.set(Permission.objects.filter(codename__in=["view_tournament", "view_division"]))
        self.client.force_login(user)
        url = self.section("division")
        self.assertEqual(self.client.get(url).status_code, 200)
        self.assertEqual(self.client.post(url, {}).status_code, 403)
        self.assertEqual(self.client.get(self.section("stage")).status_code, 403)

    def test_add_records(self):
        athlete_url = reverse("admin:athletes_athlete_add")
        self.assertEqual(self.client.post(athlete_url, {"name": "Иван", "gender": "male"}).status_code, 302)
        athlete = Athlete.objects.get()
        self.assertIsNone(athlete.grade)
        Division.objects.create(tournament=self.event, div="men", title="Зачёт", team_size=1, position=1)
        data = dict(tournament=self.event.pk, sportsman=athlete.pk, div="men", result_no=1, slot=1)
        url = reverse("admin:tournaments_member_add")
        self.assertEqual(self.client.post(url, data).status_code, 302)
        self.assertIsNone(Member.objects.get().team_name)
        listing = reverse("admin:tournaments_member_changelist")
        self.assertContains(self.client.get(listing, {"tournament__id__exact": self.event.pk}), "Иван")
        rating = reverse("admin:athletes_rating_add")
        data = dict(tournament=self.event.pk, sportsman=athlete.pk, year=self.year.pk, points="5")
        self.assertEqual(self.client.post(rating, data).status_code, 302)
        self.assertEqual(self.client.post(reverse("admin:news_news_add"), {"title": "Новости"}).status_code, 302)

    def test_tournament_form(self):
        url = reverse("admin:tournaments_tournament_add")
        data = dict(year=self.year.pk, name="Чемпионат", starts_on="01.01.2026", ends_on="02.01.2026",
                    tournament_type="pins_total", venue="СПб", state="draft")
        self.assertEqual(self.client.post(url, data).status_code, 302)
        self.assertContains(self.client.post(url, dict(data, ends_on="31.12.2025")), "раньше даты начала")
