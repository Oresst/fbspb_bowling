from datetime import date

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.core.models import Year
from apps.tournaments.models import Tournament, TournamentType
from apps.tournaments.result_import import import_report
from apps.tournaments.result_schema import Report


class PinsTotalTests(TestCase):
    def setUp(self):
        self.event = Tournament.objects.create(
            year=Year.objects.create(year=2026), name="Пулковский Меридиан — 9-й этап",
            tournament_type=TournamentType.PINS_TOTAL, venue="БЦ «Русское Поле»",
            starts_on=date(2026, 11, 9), ends_on=date(2026, 11, 9),
        )

    def test_equal_totals_follow_protocol_and_highlight_best_games(self):
        report = Report(
            tournament_type="pins_total", news={"title": self.event.name, "publish": True},
            divisions=[{
                "code": "men", "title": "Мужчины",
                "members": [
                    {"ref": "a", "name": "Антонов Иван", "gender": "male", "result_no": 1},
                    {"ref": "b", "name": "Петров Пётр", "gender": "male", "result_no": 2, "grade": "КМС"},
                ],
                "stages": [{
                    "code": "main", "title": "6 игр",
                    "results": [{"result_no": 1, "final_place": 2}, {"result_no": 2, "final_place": 1}],
                    "performances": [
                        {"ref": "a", "games": [300, 0, 200, 200, 200, 180]},
                        {"ref": "b", "games": [200, 200, 180, 170, 170, 160]},
                    ],
                }],
            }],
        )
        result = import_report(self.event.pk, report)
        response = self.client.get(reverse("core:news_detail", args=[result["news_id"]]))
        self.assertTemplateUsed(response, "news/tournaments/pins_total.html")
        self.assertEqual(response.context["stamp"], "9-й этап")
        first, second = response.context["groups"][0]["rows"]
        self.assertEqual(first["name"], "Петров Пётр")
        self.assertEqual(first["total"], 1080)
        self.assertEqual(second["average"], 180)
        self.assertContains(response, first["profile"])
        self.assertContains(response, "Петров Пётр · КМС")
        self.assertContains(response, 'class="best"', count=4)
        self.assertContains(response, 'class="perfect"', count=2)
        self.assertContains(response, 'colspan="10"')
        self.assertNotContains(response, "Развернуть все")

    def test_no_results(self):
        article = self.event.news.create(title=self.event.name, published_at=timezone.now())
        response = self.client.get(reverse("core:news_detail", args=[article.pk]))
        self.assertContains(response, "Пулковский Меридиан")
        self.assertNotContains(response, 'class="scores"')
