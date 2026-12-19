import json
from datetime import date

from django.test import TestCase
from django.urls import reverse

from apps.core.models import Year
from apps.tournaments.models import Division, Game, Member, Stage, Tournament, TournamentType

from .models import Athlete


class StatisticsTests(TestCase):
    def add_games(self, athlete, kind, stages, year=2026):
        season, _ = Year.objects.get_or_create(year=year)
        event = Tournament.objects.create(
            name=kind.label, tournament_type=kind, year=season, venue="СПб",
            starts_on=date(year, 1, 1), ends_on=date(year, 1, 2),
        )
        division = dict(tournament=event, div="open")
        Division.objects.create(**division, title="Общий зачёт", team_size=1, position=1)
        member = Member.objects.create(**division, sportsman=athlete)
        for position, scores in enumerate(stages, start=1):
            code = f"stage{position}"
            Stage.objects.create(**division, code=code, title=code, position=position)
            for number, pins in enumerate(scores, start=1):
                Game.objects.create(
                    **division, stage_code=code, member=member, game_no=number, pins=pins, bonus=10,
                )

    def statistics(self, **params):
        response = self.client.get(reverse("core:statistic"), params)
        self.assertContains(response, "data-statistics=")
        return json.loads(response.context["statistics_data"])

    def test_archive_only_for_selected_year(self):
        data = self.statistics(year="2024", gender="male")
        self.assertEqual(len(data["male"]), 63)
        self.assertEqual(len(data["female"]), 29)
        self.assertEqual(self.statistics(year="invalid"), {"male": [], "female": []})

    def test_all_individual_games_without_bonus(self):
        athlete = Athlete.objects.create(name="Игрок", gender="male")
        self.add_games(athlete, TournamentType.DOUBLES, [[100, 150], [200]])
        self.add_games(athlete, TournamentType.FINAL_A, [[300]])
        self.add_games(athlete, TournamentType.FINAL_B, [[250]])
        self.add_games(athlete, TournamentType.MASTERS, [[180]], year=2025)
        for kind in (TournamentType.NON_RATED, TournamentType.MIXED_FOURS, TournamentType.BAKER_FIVES):
            self.add_games(athlete, kind, [[90]])
        data = self.statistics(year=2026)
        self.assertEqual(data["female"], [])
        self.assertEqual(data["male"], [dict(
            athlete_id=athlete.pk, profile_url=f"/profile/db/{athlete.pk}/?year=2026",
            place=1, name="Игрок", grade=None, games=5, worst=100, best=300, total=1000, average=200,
        )])
        self.assertEqual(self.statistics(year=2025)["male"][0]["total"], 180)

    def test_places_by_average_for_each_gender_and_distinct_athletes(self):
        for gender, pins in [("male", [180, 200]), ("male", [240]), ("female", [210])]:
            athlete = Athlete.objects.create(name="Тёзка", gender=gender)
            self.add_games(athlete, TournamentType.ROUND_ROBIN, [pins])
        data = self.statistics()
        self.assertEqual([(row["place"], row["average"]) for row in data["male"]], [(1, 240), (2, 190)])
        self.assertEqual(data["female"][0]["place"], 1)

    def test_profile_and_statistics_exclude_all_zero_games(self):
        athlete = Athlete.objects.create(name="Игрок", gender="male")
        self.add_games(athlete, TournamentType.PINS_TOTAL, [[0, 0]])
        self.add_games(athlete, TournamentType.FINAL_B, [[0, 300], [150]])
        self.add_games(athlete, TournamentType.MASTERS, [[225]], year=2025)
        player = self.statistics(year=2026)["male"][0]
        self.assertEqual(player["games"], 2)
        self.assertEqual(player["worst"], 150)
        self.assertEqual(player["average"], 225)
        response = self.client.get(player["profile_url"])
        self.assertEqual(response.context["seasons"], [2026, 2025])
        self.assertEqual(response.context["stats"]["average"], 225)
        self.assertEqual(len(response.context["results"]), 1)
        self.assertEqual(response.context["results"][0]["scores"], [300, 150])
        self.assertContains(response, 'class="perfect"')
