from collections import defaultdict
from datetime import date

from django.test import SimpleTestCase, TestCase
from django.urls import reverse
from django.utils import timezone

from apps.athletes.models import Athlete
from apps.core.models import Year
from apps.tournaments.models import Division, Game, Member, MatchKind, Outcome, Stage, StageResult, Tournament, TournamentType
from .models import News
from .spb_championship import championship_panels


class ChampionshipTests(TestCase):
    def setUp(self):
        tournament = Tournament.objects.create(
            year=Year.objects.create(year=2026), name="Чемпионат Санкт-Петербурга",
            tournament_type=TournamentType.SPB_CHAMPIONSHIP,
            starts_on=date(2026, 8, 21), ends_on=date(2026, 8, 23), venue="Санкт-Петербург",
        )
        article = News.objects.create(tournament=tournament, title=tournament.name, published_at=timezone.now())
        self.url = reverse("core:news_detail", args=[article.pk])
        self.div = dict(tournament=tournament, div="men")

    def test_without_results_or_photo(self):
        response = self.client.get(self.url)
        self.assertTemplateUsed(response, "news/tournaments/spb_championship.html")
        self.assertNotContains(response, 'class="teamphoto"')
        self.assertNotContains(response, 'class="scores"')

    def test_qualification_and_final(self):
        Division.objects.create(**self.div, title="Мужчины", position=1, team_size=1)
        for index, code in enumerate(("qual12", "qual18", "final"), 1):
            Stage.objects.create(**self.div, code=code, title=code, position=index)
        for number in (1, 2):
            athlete = Athlete.objects.create(name=f"Спортсмен {number}", gender="male")
            base = dict(**self.div, result_no=number)
            member = Member.objects.create(**base, sportsman=athlete, slot=1)
            StageResult.objects.create(**base, stage_code="qual12", stage_place=number)
            StageResult.objects.create(**base, stage_code="qual18", stage_place=3-number, carry_pins=2400)
            for i in range(18):
                Game.objects.create(
                    **base, member=member, stage_code="qual12" if i < 12 else "qual18",
                    game_no=i + 1 if i < 12 else i - 11, block_no=i // 6 + 1, pins=200 if i < 12 else 210,
                )
            StageResult.objects.create(
                **base, stage_code="final", match_no=1, match_kind="gold", side=number,
                outcome="won" if number == 1 else "lost", final_place=number,
            )
            Game.objects.create(**base, member=member, stage_code="final", game_no=1, pins=301-number)

        response = self.client.get(self.url)
        final, after18, after12 = response.context["groups"][0]["panels"]
        self.assertEqual([panel["key"] for panel in (final, after18, after12)], ["final", "qual18", "qual12"])
        self.assertEqual(final["matches"][0]["sides"][0]["score"], 300)
        self.assertEqual(after12["rows"][0]["total"], 2400)
        self.assertEqual(after12["advanced"], 2)
        leader = after18["rows"][0]
        self.assertEqual(leader["name"], "Спортсмен 2")
        self.assertEqual(leader["total"], 3660)
        self.assertEqual(leader["blocks"][2]["games"][-1], (18, 210))


class ChampionshipPanelsTests(SimpleTestCase):
    def test_stepladder_keeps_matches_with_same_number_separate(self):
        people = {n: {"name": str(n)} for n in range(1, 5)}
        results = [StageResult(result_no=n, stage_code="qual18", stage_place=n) for n in people]
        for code, winner, loser in (("quarter", 3, 4), ("semi", 2, 3), ("final", 1, 2)):
            kind = MatchKind.GOLD if code == "final" else MatchKind.REGULAR
            for number in (winner, loser):
                results.append(StageResult(
                    result_no=number, stage_code=code, match_kind=kind, match_no=1,
                    outcome=Outcome.WON if number == winner else Outcome.LOST,
                    final_place=number if number == loser or code == "final" else None,
                ))

        panels = championship_panels(people, results, defaultdict(list))
        self.assertEqual([panel["key"] for panel in panels], ["final", "semi", "quarter", "qual18"])
        self.assertEqual(panels[-1]["advanced"], 4)
        for panel in panels[:-1]:
            self.assertEqual(len(panel["matches"]), 1)
            sides = panel["matches"][0]["sides"]
            self.assertEqual([side["winner"] for side in sides], [True, False])
