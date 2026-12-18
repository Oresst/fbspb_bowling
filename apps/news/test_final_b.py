from datetime import date

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.core.models import Year
from apps.tournaments.models import Tournament, TournamentType
from apps.tournaments.result_import import import_report
from apps.tournaments.result_schema import Report


class FinalBTests(TestCase):
    def setUp(self):
        self.event = Tournament.objects.create(
            year=Year.objects.create(year=2026), name="Финал Б", tournament_type=TournamentType.FINAL_B,
            starts_on=date(2026, 11, 10), ends_on=date(2026, 11, 10), venue="БЦ «Русское Поле»",
        )

    def test_elimination_stages_and_ratings(self):
        report = Report(
            tournament_type="final_b", news={"title": "Финал Б", "publish": True},
            divisions=[{
                "code": "women", "title": "Женщины",
                "members": [
                    {"ref": "a", "name": "Липкина Светлана", "gender": "female", "result_no": 1},
                    {"ref": "b", "name": "Дудина Ксения", "gender": "female", "result_no": 2},
                    {"ref": "c", "name": "Иванова Надежда", "gender": "female", "result_no": 3},
                ],
                "stages": [
                    {
                        "code": "first", "title": "1-й этап",
                        "results": [
                            {"result_no": 1, "stage_place": 2},
                            {"result_no": 2, "stage_place": 1},
                            {"result_no": 3, "stage_place": 3, "final_place": 3, "official_total": 0},
                        ],
                        "performances": [
                            {"ref": "a", "games": [180, 199]},
                            {"ref": "b", "games": [200, 185]},
                            {"ref": "c", "games": [0, 0]},
                        ],
                    },
                    {
                        "code": "last", "title": "Финал",
                        "results": [{"result_no": 1, "final_place": 1}, {"result_no": 2, "final_place": 2}],
                        "performances": [{"ref": "a", "games": [190]}, {"ref": "b", "games": [189]}],
                    },
                ],
            }],
        )
        result = import_report(self.event.pk, report)
        response = self.client.get(reverse("core:news_detail", args=[result["news_id"]]))
        self.assertTemplateUsed(response, "news/tournaments/final_b.html")
        group = response.context["groups"][0]
        winner, runner_up, eliminated = group["players"]
        self.assertEqual(winner["name"], "Липкина Светлана")
        self.assertEqual(winner["points"], 4)
        self.assertEqual(winner["legs"][0]["total"], 379)
        self.assertEqual(eliminated["legs"][0]["total"], 0)
        self.assertIsNone(eliminated["legs"][1])
        first, final = group["panels"]
        self.assertEqual(first["rows"][0]["player"], runner_up)
        self.assertEqual(first["passed"], 2)
        self.assertEqual(final["difference"], 1)
        self.assertContains(response, winner["profile"])
        self.assertContains(response, "180 + 199")
        self.assertNotContains(response, "Развернуть все")

    def test_article_without_results(self):
        article = self.event.news.create(title="Финал Б", published_at=timezone.now())
        response = self.client.get(reverse("core:news_detail", args=[article.pk]))
        self.assertContains(response, "Финал Б")
        self.assertNotContains(response, 'class="scores"')
        self.assertNotContains(response, 'js/round-robin.js')
