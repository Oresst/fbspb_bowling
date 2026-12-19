from datetime import date

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.athletes.models import Athlete, Rating
from apps.core.models import Year
from apps.tournaments.models import Division, Game, Member, Stage, StageResult, TeamRound, Tournament, TournamentType
from .models import News


class MixedFoursTests(TestCase):
    def setUp(self):
        self.event = Tournament.objects.create(
            year=Year.objects.create(year=2026), name="Чемпионат Санкт-Петербурга — Смешанные четвёрки",
            tournament_type=TournamentType.MIXED_FOURS, starts_on=date(2026, 10, 19),
            ends_on=date(2026, 10, 20), venue="БЦ «Русское Поле»",
        )
        article = News.objects.create(tournament=self.event, title=self.event.name, published_at=timezone.now())
        self.url = reverse("core:news_detail", args=[article.pk])

    def test_no_results(self):
        response = self.client.get(self.url)
        self.assertTemplateUsed(response, "news/tournaments/mixed_fours.html")
        self.assertEqual(response.context["headline"], "Чемпионат Санкт-Петербурга")
        self.assertEqual(response.context["panels"], [])

    def test_team_games_bye_and_roll_off(self):
        base = dict(tournament=self.event, div="mixed")
        Division.objects.create(**base, title="Микс", team_size=4, position=1)
        for i, code in enumerate(("qual", "semi", "final"), 1):
            Stage.objects.create(**base, code=code, position=i, title=code)
        for side, number in enumerate((4, 1), 1):
            team = dict(**base, result_no=number)
            for slot in range(1, 5):
                athlete = Athlete.objects.create(name=f"Игрок {number} {slot}", gender="male" if slot <= 2 else "female")
                Member.objects.create(**team, sportsman=athlete, slot=slot)
            StageResult.objects.create(**team, stage_code="qual", stage_place=side)
            TeamRound.objects.create(**team, stage_code="qual", round_no=1, pins_1=170, pins_2=200, points=6)
            TeamRound.objects.create(**team, stage_code="qual", round_no=2, pins_1=180, pins_2=190, is_bye=True)
            StageResult.objects.create(
                **team, stage_code="semi", match_kind="regular", match_no=1, side=side, series_score=1,
                roll_off="9 X 9 8" if side == 1 else "X 7 7 X", outcome="won" if side == 1 else "lost",
            )
            StageResult.objects.create(
                **team, stage_code="final", match_kind="gold", match_no=1, side=side,
                series_score=0 if side == 1 else 2, final_place=3-side,
            )
            for code in ("semi", "final"):
                TeamRound.objects.create(**team, stage_code=code, round_no=1, pins_1=170+side, pins_2=200+side)
        response = self.client.get(self.url)
        final, semi, qual = response.context["panels"]
        self.assertTrue(final["cards"][0]["sides"][1]["won"])
        self.assertEqual([side["roll_total"] for side in semi["cards"][0]["sides"]], [36, 34])
        team = qual["teams"][0]
        self.assertEqual((team["total"], team["average"], team["points"]), (740, 185, 6))
        self.assertEqual(len(team["people"]), 4)
        self.assertContains(response, team["people"][0]["profile"])
        self.assertContains(response, "Без соперника", count=2)
        self.assertFalse(Game.objects.exists())
        self.assertFalse(Rating.objects.exists())
