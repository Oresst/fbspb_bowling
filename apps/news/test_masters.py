import json
from datetime import date

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.athletes.models import Athlete
from apps.core.models import Year
from apps.tournaments.models import (
    Division, Game, MatchKind, Member, Outcome, Stage, StageResult, Tournament, TournamentType,
)
from .models import News


class MastersTests(TestCase):
    def test_no_example_on_public_pages(self):
        self.assertEqual(self.client.get("/news/archive/114/").status_code, 404)
        for name in ("home", "news"):
            self.assertNotContains(self.client.get(reverse("core:" + name)), "Мастерс 2026")

    def test_database_match_and_template_selection(self):
        tournament = Tournament.objects.create(
            name="Другой заголовок", year=Year.objects.create(year=2026),
            starts_on=date(2026, 3, 1), ends_on=date(2026, 3, 1),
            tournament_type=TournamentType.MASTERS, venue="Санкт-Петербург",
            pdf_key="2026/protocols/test.pdf", pdf_filename="test.pdf",
        )
        article = News.objects.create(
            tournament=tournament, title="Турнир", description="Репортаж", published_at=timezone.now(),
        )
        url = reverse("core:news_detail", args=[article.pk])
        empty = self.client.get(url)
        self.assertTemplateUsed(empty, "news/tournaments/masters.html")
        self.assertNotContains(empty, "Результаты матчей")
        self.assertContains(empty, "Репортаж")
        division = dict(tournament=tournament, div="women")
        Division.objects.create(**division, title="Женщины", position=1, team_size=1)
        Stage.objects.create(**division, title="Финал", code="final", position=1)
        stage = dict(**division, stage_code="final")
        for side, games in enumerate(([150, 170, 180], [160, 160, 180]), 1):
            athlete = Athlete.objects.create(name=f"Игрок {side}", gender="female")
            member = Member.objects.create(**division, sportsman=athlete, slot=1, result_no=side)
            StageResult.objects.create(
                **stage, result_no=side, side=side, match_kind=MatchKind.GOLD, match_no=1,
                outcome=Outcome.WON if side == 2 else Outcome.LOST, series_score="1.50",
                roll_off="9 X" if side == 2 else "9 8",
            )
            for number, pins in enumerate(games, 1):
                Game.objects.create(**stage, result_no=side, member=member, game_no=number, pins=pins)

        response = self.client.get(url)
        self.assertContains(response, "1,5", count=2)
        self.assertContains(response, "9 X")
        self.assertContains(response, "Ролл-офф")
        self.assertNotContains(response, "За 3-е место")
        winner = response.context["panels"][0]["tables"][0]["rows"][0]
        self.assertEqual(winner["name"], "Игрок 2")
        self.assertEqual([cell["won"] for cell in winner["cells"]], [True, False, False])
        results = self.client.get(reverse("core:results"), {"year": 2026})
        self.assertEqual(json.loads(results.context["results_data"])[0]["news_url"], url)

        tournament.tournament_type = TournamentType.NON_RATED
        tournament.save()
        self.assertTemplateUsed(self.client.get(url), "news/detail.html")
