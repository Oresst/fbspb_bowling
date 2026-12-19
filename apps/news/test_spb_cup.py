from datetime import date

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.athletes.models import Athlete
from apps.core.models import Year
from apps.tournaments.models import Division, Game, Member, Stage, StageResult, Tournament, TournamentType
from .models import News


class CupTests(TestCase):
    def setUp(self):
        self.event = Tournament.objects.create(
            year=Year.objects.create(year=2026), name="Кубок Санкт-Петербурга",
            tournament_type=TournamentType.SPB_CUP,
            starts_on=date(2026, 6, 13), ends_on=date(2026, 6, 14), venue="Санкт-Петербург",
        )
        article = News.objects.create(tournament=self.event, title=self.event.name, published_at=timezone.now())
        self.url = reverse("core:news_detail", args=[article.pk])

    def test_no_results(self):
        response = self.client.get(self.url)
        self.assertTemplateUsed(response, "news/tournaments/spb_cup.html")
        self.assertNotContains(response, 'class="scores"')

    def test_two_game_match_and_qualification_only_player(self):
        div = dict(tournament=self.event, div="men")
        Division.objects.create(**div, title="Мужчины", position=1, team_size=1)
        Stage.objects.create(**div, code="qual", title="Квалификация", position=1)
        Stage.objects.create(**div, code="final", title="Финалы", position=2)
        for number, games in enumerate(((188, 201), (207, 189), ()), 1):
            base = dict(**div, result_no=number)
            athlete = Athlete.objects.create(name=f"Спортсмен {number}", gender="male")
            member = Member.objects.create(**base, sportsman=athlete, slot=1)
            StageResult.objects.create(**base, stage_code="qual", stage_place=number)
            for i in range(1, 7):
                Game.objects.create(**base, member=member, stage_code="qual", game_no=i, pins=200)
            if games:
                StageResult.objects.create(
                    **base, stage_code="final", match_no=1, match_kind="gold", side=number,
                    outcome="won" if number == 2 else "lost", final_place=3 - number,
                )
                for i, pins in enumerate(games, 1):
                    Game.objects.create(**base, member=member, stage_code="final", game_no=i, pins=pins)

        response = self.client.get(self.url)
        final, qualification, standings = response.context["groups"][0]["panels"]
        self.assertEqual([row["total"] for row in final["matches"][0]["sides"]], [389, 396])
        self.assertTrue(final["matches"][0]["sides"][1]["winner"])
        self.assertEqual(len(qualification["rows"]), 3)
        self.assertEqual(qualification["rows"][0]["average"], 200)
        self.assertContains(response, "Вне плей-офф")
        self.assertEqual([row["name"] for row in standings["rows"]], ["Спортсмен 2", "Спортсмен 1"])
