from datetime import date

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.athletes.models import Athlete
from apps.core.models import Year
from apps.tournaments.models import Division, Game, Member, Stage, StageResult, Tournament, TournamentType
from .models import News


class FinalATests(TestCase):
    def setUp(self):
        day = date(2026, 3, 24)
        self.event = Tournament.objects.create(
            year=Year.objects.create(year=2026), name="Финал А", tournament_type=TournamentType.FINAL_A,
            starts_on=day, ends_on=day, venue="Санкт-Петербург",
        )
        article = News.objects.create(tournament=self.event, title=self.event.name, published_at=timezone.now())
        self.url = reverse("core:news_detail", args=[article.pk])

    def test_no_results(self):
        response = self.client.get(self.url)
        self.assertTemplateUsed(response, "news/tournaments/final_a.html")
        self.assertNotContains(response, 'class="scores"')

    def test_different_draws_and_winner_by_total(self):
        for position, (gender, code) in enumerate((("male", "eighth"), ("female", "quarter")), 1):
            div = dict(tournament=self.event, div=gender)
            Division.objects.create(**div, title=gender, position=position, team_size=1)
            Stage.objects.create(**div, code=code, title=code, position=1)
            for side, games in enumerate(((200, 150), (180, 190)), 1):
                base = dict(**div, result_no=side)
                athlete = Athlete.objects.create(name=f"Игрок {gender} {side}", gender=gender)
                member = Member.objects.create(**base, sportsman=athlete, slot=1)
                StageResult.objects.create(
                    **base, stage_code=code, match_no=1, match_kind="regular", side=side,
                    final_place=(9 if code == "eighth" else 5) if side == 1 else None,
                )
                for number, pins in enumerate(games, 1):
                    Game.objects.create(**base, member=member, stage_code=code, game_no=number, pins=pins)

        response = self.client.get(self.url)
        self.assertNotContains(response, 'data-stage="qual"')
        men, women = response.context["groups"]
        for group, code in ((men, "eighth"), (women, "quarter")):
            match, standings = group["panels"]
            self.assertEqual(match["key"], code)
            self.assertEqual(standings["key"], "standings")
            sides = match["matches"][0]["sides"]
            self.assertEqual([(side["total"], side["winner"]) for side in sides], [(350, False), (370, True)])
