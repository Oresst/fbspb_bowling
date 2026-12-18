import json
import re
from datetime import date
from html import unescape

from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from apps.core.models import Year
from apps.tournaments.models import Tournament, TournamentType
from .models import Athlete, Rating
from .standings import calculate_row


class ScoreTests(SimpleTestCase):
    def test_two_lowest_including_a_miss(self):
        row = calculate_row("А", [20, 0, 3, 17])
        self.assertEqual(row["total"], 40)
        self.assertEqual(row["adjusted"], 37)
        self.assertEqual(row["scores"], [(20, False), (0, True), (3, True), (17, False)])

    def test_equal_scores_exclude_only_first_two(self):
        for value in (0, 5):
            row = calculate_row("Б", [value, value, value, 10])
            self.assertEqual(row["adjusted"], value + 10)
            self.assertEqual([removed for _, removed in row["scores"]], [True, True, False, False])

    def test_only_finals_and_one_other_event(self):
        for scores in ([1, 2], [1, 2, 15]):
            row = calculate_row("Игрок", scores, final_indices={0, 1})
            self.assertEqual(row["adjusted"], 3)

    def test_short_season(self):
        for scores in ([], [10], [10, 12]):
            row = calculate_row("В", scores)
            self.assertEqual(row["adjusted"], sum(scores))
            self.assertFalse(any(excluded for _, excluded in row["scores"]))

    def test_deductions_start_at_three_events(self):
        row = calculate_row("Г", [10, 0, 12])
        self.assertEqual(row["adjusted"], 12)
        self.assertEqual(row["scores"], [(10, True), (0, True), (12, False)])


class RatingPageTests(TestCase):
    def test_empty_standings_and_links(self):
        url = reverse("core:rating")
        self.assertContains(self.client.get(reverse("core:home")), f'href="{url}"', count=2)
        response = self.client.get(url)
        attribute = re.search(r'data-ratings="([^"]+)"', response.content.decode())
        self.assertIsNotNone(attribute)
        data = json.loads(unescape(attribute[1]))
        self.assertEqual(response.context["seasons"], [])
        self.assertIsNone(response.context["year"])
        self.assertEqual(data, {"male": [], "female": [], "events": []})
        self.assertContains(response, "Рейтинговых начислений пока нет")
        self.assertContains(response, 'aria-current="page"')

    def test_short_season_shows_only_total_on_both_pages(self):
        year = Year.objects.create(year=2026)
        athlete = Athlete.objects.create(name="Игрок", gender="male")
        for day in (1, 2, 3):
            event = Tournament.objects.create(
                year=year, name=f"Этап {day}", tournament_type=TournamentType.PINS_TOTAL,
                starts_on=date(2026, 1, day), ends_on=date(2026, 1, day), venue="СПб",
            )
            Rating.objects.create(year=year, tournament=event, sportsman=athlete, points=10)
            response = self.client.get(reverse("core:rating"))
            home = self.client.get(reverse("core:home"))
            leader = home.context["rating_groups"][0][1][0]
            if day < 3:
                self.assertContains(response, "Общий рейтинг")
                self.assertNotContains(response, 'class="adjusted"')
                self.assertNotContains(response, "с вычетом")
                self.assertEqual(leader["adjusted"], day * 10)
            else:
                self.assertContains(response, 'class="adjusted"', count=2)
                self.assertContains(response, "с вычетом")
                self.assertEqual(leader["adjusted"], 10)

    def test_short_name_in_standings_and_profile_chart(self):
        year = Year.objects.create(year=2026)
        athlete = Athlete.objects.create(name="Игрок", gender="male")
        event = Tournament.objects.create(
            year=year, name="Пулковский Меридиан — 10-й этап", short_name="ПМ-10",
            tournament_type=TournamentType.ROUND_ROBIN, venue="СПб",
            starts_on=date(2026, 11, 30), ends_on=date(2026, 12, 1),
        )
        Rating.objects.create(year=year, tournament=event, sportsman=athlete, points=20)
        response = self.client.get(reverse("core:rating"))
        self.assertContains(response, f'title="{event.name}"><span>ПМ-10</span>')
        season = json.loads(response.context["rating_data"])
        self.assertEqual(season["events"], [{"name": event.name, "label": "ПМ-10"}])
        profile = self.client.get(season["male"][0]["profile_url"])
        self.assertEqual(profile.context["results"][0]["label"], "ПМ-10")
        self.assertContains(profile, event.name)

    def test_only_selected_season_is_embedded(self):
        athlete = Athlete.objects.create(name="Игрок", gender="female")
        for number in (2025, 2026):
            year = Year.objects.create(year=number)
            tournament = Tournament.objects.create(
                year=year, name=f"Кубок {number}", tournament_type=TournamentType.SPB_CUP,
                starts_on=date(number, 1, 1), ends_on=date(number, 1, 1), venue="СПб",
            )
            Rating.objects.create(year=year, tournament=tournament, sportsman=athlete, points=5)
        url = reverse("core:rating")
        response = self.client.get(url, {"year": "2025"})
        self.assertEqual(response.context["seasons"], [2026, 2025])
        self.assertContains(response, '<option value="2025" selected>')
        season = json.loads(response.context["rating_data"])
        self.assertEqual(season["events"], [{"name": "Кубок 2025", "label": "Кубок 2025"}])
        self.assertEqual(season["female"][0]["name"], "Игрок")
        for invalid in ("unknown", "1999"):
            self.assertEqual(self.client.get(url, {"year": invalid}).context["year"], 2026)

    def test_database_scores_sorting_and_missing_tournaments(self):
        year = Year.objects.create(year=2026)
        first = Athlete.objects.create(name="Первый", gender="male")
        second = Athlete.objects.create(name="Второй", gender="male")
        woman = Athlete.objects.create(name="Третья", gender="female")
        for day, scores in enumerate([("9.25", "12"), ("9", "4"), ("8", None), ("7", "16"), ("100", None)], 1):
            event = Tournament.objects.create(
                name=f"Турнир {day}", year=year, starts_on=date(2026, 1, day),
                ends_on=date(2026, 1, day), venue="СПб",
                tournament_type=TournamentType.NON_RATED if day == 5 else TournamentType.PINS_TOTAL,
            )
            for athlete, points in zip((first, second), scores):
                if points is not None:
                    Rating.objects.create(sportsman=athlete, year=year, tournament=event, points=points)
            if day == 3:
                Rating.objects.create(sportsman=woman, year=year, tournament=event, points=6)

        url = reverse("core:rating")
        with self.assertNumQueries(2):
            response = self.client.get(url, {"year": 2026})
        season = json.loads(response.context["rating_data"])
        self.assertEqual(response.context["seasons"], [2026])
        home = self.client.get(reverse("core:home"))
        leaders = home.context["rating_groups"][0][1]
        self.assertEqual([row["name"] for row in leaders], ["Второй", "Первый"])
        self.assertContains(home, f'href="{leaders[0]["profile_url"]}"')
        self.assertContains(home, "<td>28</td>")
        self.assertEqual(len(season["events"]), 4)
        a, b = season["male"]
        self.assertEqual((a["name"], a["total"], a["adjusted"]), ("Первый", "33.25", "18.25"))
        self.assertEqual(b["scores"][2], [0, True])
        self.assertEqual(b["adjusted"], "28.00")
        self.assertEqual(b["rating_rank"], 1)
        self.assertEqual(a["rating_rank"], 2)
        self.assertContains(response, "Лидеры по рейтингу с вычетом")
        self.assertEqual(len(season["female"]), 1)
        self.assertEqual(season["female"][0]["adjusted"], "6.00")

    def test_embedded_data_is_escaped_and_empty_category_is_preserved(self):
        year = Year.objects.create(year=2027)
        name = 'Иванов "<спортсмен>" & Иван'
        athlete = Athlete.objects.create(name=name, gender="male")
        event = Tournament.objects.create(
            year=year, name="Кубок", tournament_type=TournamentType.PINS_TOTAL,
            starts_on=date(2027, 1, 1), ends_on=date(2027, 1, 1), venue="СПб",
        )
        Rating.objects.create(year=year, tournament=event, sportsman=athlete, points=4)
        response = self.client.get(reverse("core:rating"))
        self.assertNotContains(response, "<спортсмен>")
        attribute = re.search(r'data-ratings="([^"]+)"', response.content.decode())
        season = json.loads(unescape(attribute[1]))
        self.assertEqual(season["male"][0]["name"], name)
        self.assertEqual(season["female"], [])
        previous = self.client.get(reverse("core:rating"), {"year": 2026})
        self.assertEqual(previous.context["year"], 2027)

    def test_final_types_always_count_even_when_missed(self):
        year = Year.objects.create(year=2026)
        athlete = Athlete.objects.create(name="Игрок", gender="male")
        other = Athlete.objects.create(name="Другой", gender="male")
        for day, (kind, points) in enumerate([
            (TournamentType.FINAL_A, 1), (TournamentType.FINAL_B, None),
            (TournamentType.PINS_TOTAL, 5), (TournamentType.ROUND_ROBIN, 7),
            (TournamentType.PINS_TOTAL, 10),
        ], 1):
            event = Tournament.objects.create(
                year=year, name=f"Турнир {day}", tournament_type=kind,
                starts_on=date(2026, 1, day), ends_on=date(2026, 1, day), venue="СПб",
            )
            Rating.objects.create(year=year, tournament=event, sportsman=other, points=2)
            if points is not None:
                Rating.objects.create(year=year, tournament=event, sportsman=athlete, points=points)
        response = self.client.get(reverse("core:rating"))
        first = json.loads(response.context["rating_data"])["male"][0]
        self.assertEqual(first["adjusted"], "11.00")
        self.assertEqual(first["scores"], [
            ["1.00", False], [0, False], ["5.00", True], ["7.00", True], ["10.00", False],
        ])
