from datetime import date

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.athletes.models import Athlete
from apps.core.models import Year
from apps.tournaments.models import Division, Game, Member, Stage, StageResult, Tournament, TournamentType
from .models import News


class RoundRobinTests(TestCase):
    def setUp(self):
        self.event = Tournament.objects.create(
            year=Year.objects.create(year=2026), name="ПМ", tournament_type=TournamentType.ROUND_ROBIN,
            starts_on=date(2026, 11, 30), ends_on=date(2026, 12, 1), venue="Санкт-Петербург",
        )
        article = News.objects.create(
            tournament=self.event, title="Пулковский Меридиан — 10-й этап", published_at=timezone.now(),
        )
        self.url = reverse("core:news_detail", args=[article.pk])

    def add_division(self, code, games):
        div = dict(tournament=self.event, div=code)
        Division.objects.create(**div, title=code, position=1 if code == "men" else 2, team_size=1)
        for index, stage in enumerate(("qual", "final"), 1):
            Stage.objects.create(**div, code=stage, title=stage, position=index)
        for number in (1, 2):
            athlete = Athlete.objects.create(name=f"Игрок {code} {number}", gender="male" if code == "men" else "female")
            member = Member.objects.create(**div, result_no=number, sportsman=athlete, slot=1)
            base = dict(**div, result_no=number)
            StageResult.objects.create(**base, stage_code="qual", stage_place=number,
                                       final_place=number if number == 2 else None)
            Game.objects.create(**base, member=member, stage_code="qual", game_no=1, pins=180)
            if number == 1:
                StageResult.objects.create(**base, stage_code="final", carry_pins=180, final_place=1)
                for i, pins in enumerate(games, 1):
                    Game.objects.create(**base, member=member, stage_code="final", game_no=i, pins=pins, bonus=5)

    def test_two_divisions_carry_and_bonus(self):
        self.add_division("men", [220, 200])
        self.add_division("women", [190])
        response = self.client.get(self.url)
        self.assertTemplateUsed(response, "news/tournaments/round_robin.html")
        self.assertEqual(response.context["stamp"], "10-й этап")
        article = response.context["article"]
        article.refresh_from_db()
        self.assertEqual(article.views_count, 1)
        men, women = response.context["groups"]
        self.assertEqual(len(men["qual"]), 2)
        self.assertEqual(len(men["final"]), 1)
        winner = men["final"][0]
        self.assertEqual(winner["total"], 610)
        self.assertEqual(winner["average"], 200)
        self.assertEqual(winner["final"]["bonus"], 10)
        self.assertEqual(women["final"][0]["total"], 375)
        self.assertContains(response, winner["profile"])
        self.assertContains(response, "Игрок women 2")

    def test_without_results(self):
        response = self.client.get(self.url)
        self.assertEqual(response.context["groups"], [])
        self.assertNotContains(response, 'class="scores"')
