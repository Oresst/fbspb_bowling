import json
from datetime import date
from pathlib import Path
from unittest.mock import patch

from django.conf import settings
from django.db import IntegrityError
from django.test import TestCase, override_settings
from django.urls import reverse

from apps.athletes.models import Athlete, Rating
from apps.core.models import Year
from apps.news.models import News
from .models import Division, Game, Member, PersonalResult, Stage, StageResult, TeamRound, Tournament, TournamentType
from .scoring import rating_points


def example(name):
    return json.loads((Path(settings.BASE_DIR) / "docs" / f"{name}.json").read_text(encoding="utf-8"))


@override_settings(RESULTS_API_TOKEN="test-results")
class ResultsApiTests(TestCase):
    def setUp(self):
        self.event = Tournament.objects.create(
            year=Year.objects.create(year=2026), name="Этап", tournament_type=TournamentType.PINS_TOTAL,
            starts_on=date(2026, 1, 1), ends_on=date(2026, 1, 1), venue="СПб",
        )
        self.url = reverse("import_results", args=[self.event.pk])
        self.payload = example("results")
        self.payload["dry_run"] = False
        self.div = self.payload["divisions"][0]
        self.first = self.div["members"][0]

    def post(self, payload=None):
        return self.client.post(self.url, self.payload if payload is None else payload,
                                content_type="application/json", HTTP_AUTHORIZATION="Bearer test-results")

    def no_results(self):
        for model in (Division, Member, Stage, StageResult, PersonalResult, Game, TeamRound, News, Rating):
            self.assertFalse(model.objects.exists(), model.__name__)

    def test_shutova_results_belong_to_kudrina(self):
        athlete = Athlete.objects.create(name="Кудрина Полина", gender="female")
        self.first.update(name="Шутова Полина", gender="female")
        response = self.post()
        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(response.json()["created_athlete_names"], ["Петров Пётр"])
        self.assertTrue(Rating.objects.filter(tournament=self.event, sportsman=athlete).exists())
        self.assertFalse(Athlete.objects.filter(name="Шутова Полина").exists())

    def test_token_validation_and_unknown_tournament(self):
        self.assertEqual(self.client.get(self.url).status_code, 405)
        self.assertEqual(self.client.post(self.url).status_code, 401)
        self.assertEqual(self.client.post(self.url, HTTP_AUTHORIZATION="Bearer test-results").status_code, 415)
        with override_settings(RESULTS_API_TOKEN=""):
            self.assertEqual(self.post().status_code, 401)
        self.assertEqual(self.post(dict(self.payload, tournament_type="masters")).status_code, 409)
        self.assertEqual(self.post(dict(self.payload, points=30)).status_code, 400)
        self.assertEqual(self.post("{").status_code, 400)
        self.url = reverse("import_results", args=[self.event.pk + 1])
        self.assertEqual(self.post().status_code, 404)
        self.no_results()

    def test_strict_validation(self):
        stage = self.div["stages"][0]
        for pins in (301, -1, True, "100"):
            stage["performances"][0]["games"][0] = pins
            self.assertEqual(self.post().status_code, 400)
        stage["performances"][0]["games"][0] = 200
        stage["results"][0].pop("final_place")
        self.assertEqual(self.post().status_code, 400)
        self.no_results()

    def test_dry_run_then_commit_and_duplicate(self):
        preview = self.post(example("results"))
        self.assertEqual(preview.status_code, 200, preview.content)
        expected_names = ["Иванов Иван", "Петров Пётр"]
        self.assertEqual(preview.json()["created_athletes"], 2)
        self.assertEqual(preview.json()["created_athlete_names"], expected_names)
        self.assertEqual([row["points"] for row in preview.json()["ratings"]], [20, 19])
        self.no_results()
        self.assertFalse(Athlete.objects.exists())
        response = self.post()
        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(Game.objects.count(), 12)
        self.assertEqual(Rating.objects.count(), 2)
        self.assertIsNone(News.objects.get().published_at)
        self.assertEqual(response.json()["created_athlete_names"], expected_names)
        self.assertEqual(response.json()["created_athletes"], 2)
        self.assertEqual(self.post().status_code, 409)
        self.assertEqual(Athlete.objects.count(), 2)
        self.assertEqual(Game.objects.count(), 12)
        self.assertEqual(Rating.objects.count(), 2)

    def test_import_fills_only_missing_grades_after_commit(self):
        first = Athlete.objects.create(name="Иванов Иван", gender="male")
        second = Athlete.objects.create(name="Петров Пётр", gender="male", grade="МС")
        self.first["grade"] = "КМС"
        self.div["members"][1].update(athlete_id=second.pk, grade="1")

        preview = self.post(dict(self.payload, dry_run=True))
        self.assertEqual(preview.status_code, 200, preview.content)
        first.refresh_from_db()
        self.assertIsNone(first.grade)
        self.no_results()

        response = self.post()
        self.assertEqual(response.status_code, 201, response.content)
        first.refresh_from_db()
        second.refresh_from_db()
        self.assertEqual(first.grade, "КМС")
        self.assertEqual(second.grade, "МС")
        self.assertEqual(Member.objects.get(sportsman=second).grade, "1")
        self.assertEqual(response.json()["created_athletes"], 0)

    def test_explicit_id_with_blank_grade_and_missing_protocol_grade(self):
        first = Athlete.objects.create(name="Иванов Иван", gender="male", grade="")
        second = Athlete.objects.create(name="Петров Пётр", gender="male")
        self.first.update(athlete_id=first.pk, grade="1")
        response = self.post()
        self.assertEqual(response.status_code, 201, response.content)
        first.refresh_from_db()
        second.refresh_from_db()
        self.assertEqual(first.grade, "1")
        self.assertIsNone(second.grade)

    def test_only_new_athletes_are_listed(self):
        Athlete.objects.create(name="Иванов Иван", gender="male")
        preview = self.post(example("results"))
        self.assertEqual(preview.json()["created_athlete_names"], ["Петров Пётр"])
        Athlete.objects.create(name="Петров Петр", gender="male")
        response = self.post()
        self.assertEqual(response.json()["created_athlete_names"], [])
        self.assertEqual(response.json()["created_athletes"], 0)

    def test_name_question_and_confirmation(self):
        known = Athlete.objects.create(name="Иванов Иван", gender="male")
        self.first["name"] = "Иванав Ивап"
        response = self.post()
        self.assertEqual(response.status_code, 409)
        question = response.json()["questions"][0]
        self.assertIn(known.name, question["question"])
        self.assertEqual(question["candidates"][0]["distance"], 2)
        self.no_results()
        self.assertEqual(Athlete.objects.count(), 1)
        self.first["athlete_id"] = known.pk
        self.assertEqual(self.post().status_code, 201)
        self.assertEqual(known.ratings.get().points, 20)
        self.assertEqual(Athlete.objects.count(), 2)

    def test_confirm_distinct_and_normalize_spelling(self):
        Athlete.objects.create(name="Иванов Иванн", gender="male")
        known = Athlete.objects.create(name="ПЕТРОВ  ПЕТР", gender="male")
        self.first["confirm_new"] = True
        self.assertEqual(self.post().status_code, 201)
        self.assertEqual(Athlete.objects.count(), 3)
        self.assertEqual(known.ratings.get().points, 19)

    def test_close_names_in_one_document(self):
        self.div["members"][1]["name"] = "Иванов Ива"
        response = self.post()
        self.assertEqual(response.status_code, 409)
        self.assertFalse(Athlete.objects.exists())
        self.assertIsNone(response.json()["questions"][0]["candidates"][0]["athlete_id"])

    def test_late_database_error_rolls_back_everything(self):
        with patch("apps.tournaments.result_import.News.objects.create", side_effect=IntegrityError):
            self.assertEqual(self.post().status_code, 400)
        self.no_results()
        self.assertFalse(Athlete.objects.exists())
        self.assertTrue(Tournament.objects.filter(pk=self.event.pk).exists())

    def test_team_uses_individual_qualification_places(self):
        self.event.tournament_type = self.payload["tournament_type"] = "doubles"
        self.event.save()
        self.div["team_size"] = 2
        for index, person in enumerate(self.div["members"], 1):
            person.update(result_no=1, slot=index)
        stage = self.div["stages"][0]
        stage["results"] = [{"result_no": 1, "final_place": 4}]
        stage["performances"][0]["personal_place"] = 2
        stage["performances"][1]["personal_place"] = 25
        response = self.post()
        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual([item["points"] for item in response.json()["ratings"]], [19, 1])
        self.assertEqual(PersonalResult.objects.count(), 2)

    def test_masters_end_to_end(self):
        self.event.tournament_type = TournamentType.MASTERS
        self.event.save()
        payload = example("masters")
        payload["dry_run"] = False
        response = self.post(payload)
        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(Athlete.objects.count(), 24)
        self.assertCountEqual(response.json()["created_athlete_names"], Athlete.objects.values_list("name", flat=True))
        self.assertEqual(Game.objects.count(), 116)
        self.assertFalse(Rating.objects.exists())
        article = News.objects.get()
        self.assertEqual(article.tournament, self.event)
        detail = self.client.get(reverse("core:news_detail", args=[article.pk]))
        self.assertTemplateUsed(detail, "news/tournaments/masters.html")
        self.assertEqual(len(detail.context["panels"]), 2)
        self.assertContains(self.client.get(reverse("core:home")), article.title)
        stats = self.client.get(reverse("core:statistic"), {"year": 2026})
        data = json.loads(stats.context["statistics_data"])
        self.assertEqual(len(data["male"]), 16)
        self.assertEqual(len(data["female"]), 7)
        self.assertEqual(sum(row["games"] for rows in data.values() for row in rows), 114)
        profile = self.client.get(data["male"][0]["profile_url"])
        self.assertEqual(profile.context["stats"]["total"], data["male"][0]["total"])
        self.assertEqual(profile.context["seasons"], [2026])
        self.assertEqual(StageResult.objects.filter(series_score="1.5").count(), 2)

    def test_veterans_keep_protocol_zeros_without_rating(self):
        self.event.tournament_type = TournamentType.VETERANS
        self.event.save()
        payload = example("veterans")
        preview = self.post(payload)
        self.assertEqual(preview.status_code, 200, preview.content)
        self.assertEqual(preview.json()["ratings"], [])
        self.no_results()
        payload["dry_run"] = False
        saved = self.post(payload)
        self.assertEqual(saved.status_code, 201, saved.content)
        self.assertFalse(Rating.objects.exists())
        self.assertEqual(Game.objects.count(), 190)
        self.assertEqual(Game.objects.filter(pins=0).count(), 4)
        detail = self.client.get(reverse("core:news_detail", args=[saved.json()["news_id"]]))
        self.assertTemplateUsed(detail, "news/tournaments/spb_cup.html")
        self.assertNotContains(detail, "<span>Игра 2</span>")
        self.assertContains(detail, "Каждый матч состоит из одной игры.")
        for group in detail.context["groups"]:
            final, semi, qual, standings = group["panels"]
            self.assertEqual([final["key"], semi["key"], qual["key"]], ["final", "semi", "qual"])
            count = {"male": 19, "female": 10}[group["code"]]
            rows = standings["rows"]
            self.assertEqual([row["place"] for row in rows], list(range(1, count + 1)))
            champion = {"male": "Яковлев Алексей", "female": "Полянская Алена"}[group["code"]]
            self.assertEqual(rows[0]["name"], champion)
            self.assertEqual([row["name"] for row in rows[4:]], [row["name"] for row in qual["rows"][4:]])
        self.assertContains(detail, "остальные — по результатам квалификации", count=2)
        stats = self.client.get(reverse("core:statistic"), {"year": 2026})
        data = json.loads(stats.context["statistics_data"])
        self.assertEqual(sum(row["games"] for rows in data.values() for row in rows), 186)
        for gender, name in (("male", "Цапин Олег"), ("female", "Васильева Галина")):
            player = next(row for row in data[gender] if row["name"] == name)
            profile = self.client.get(player["profile_url"])
            self.assertEqual(profile.context["stats"]["games"], 6)
            self.assertGreater(profile.context["stats"]["worst"], 0)
            self.assertEqual(profile.context["results"][0]["place"], 4)

    def test_veterans_reject_two_game_duels(self):
        self.event.tournament_type = TournamentType.VETERANS
        self.event.save()
        payload = example("veterans")
        payload["divisions"][0]["stages"][1]["performances"][0]["games"].append(180)
        self.assertEqual(self.post(payload).status_code, 400)
        self.no_results()

    def test_meridian_and_team_rating_by_year(self):
        for kind in ("pins_total", "round_robin", "doubles", "mixed_doubles", "triples", "fives"):
            self.assertEqual(rating_points(kind, "male", 1, year=2022), 25)
            self.assertEqual(rating_points(kind, "female", 1, year=2022), 10)
            self.assertEqual(rating_points(kind, "male", 1, year=2023), 25)
            self.assertEqual(rating_points(kind, "female", 1, year=2023), 10)
            self.assertEqual(rating_points(kind, "male", 1, year=2024), 25)
            self.assertEqual(rating_points(kind, "male", 22, year=2024), 4)
            self.assertEqual(rating_points(kind, "male", 27, year=2024), 1)
            self.assertEqual(rating_points(kind, "female", 1, year=2024), 10)
            self.assertEqual(rating_points(kind, "male", 1, year=2025), 20)

    def test_spb_singles_rating_by_year(self):
        for kind in ("spb_cup", "spb_championship"):
            for year, male_first in ((2022, 35), (2023, 35), (2024, 35), (2025, 25), (2026, 25)):
                for gender, first in (("male", male_first), ("female", 15)):
                    with self.subTest(kind=kind, year=year, gender=gender):
                        self.assertEqual(rating_points(kind, gender, 1, year=year), first)
                        self.assertEqual(rating_points(kind, gender, 2, year=year), first - 1)
                        self.assertEqual(rating_points(kind, gender, 40, year=year), 1)

    def test_fives_individual_qualification_and_team_series(self):
        self.event.year.year = 2024
        self.event.year.save()
        self.event.tournament_type = TournamentType.FIVES
        self.event.save()
        payload = example("fives")
        preview = self.post(payload)
        self.assertEqual(preview.status_code, 200, preview.content)
        self.no_results()
        final = payload["divisions"][0]["stages"][2]
        series = final["team_rounds"][0]
        third = series.pop("pins_3")
        self.assertEqual(self.post(payload).status_code, 400)
        series["pins_3"] = third
        final["results"][0]["series_score"] = 1
        self.assertEqual(self.post(payload).status_code, 400)
        self.no_results()
        final["results"][0]["series_score"] = 2
        payload["dry_run"] = False
        saved = self.post(payload)
        self.assertEqual(saved.status_code, 201, saved.content)
        self.assertEqual(Game.objects.count(), 210)
        self.assertFalse(Game.objects.exclude(stage_code="qual").exists())
        self.assertEqual(TeamRound.objects.count(), 8)
        self.assertEqual(TeamRound.objects.filter(pins_3__isnull=True).count(), 4)
        self.assertEqual(Rating.objects.count(), 35)
        self.assertEqual(Rating.objects.get(sportsman__name="Луговой Геннадий").points, 25)
        self.assertEqual(Rating.objects.get(sportsman__name="Дудина Ксения").points, 10)
        response = self.client.get(reverse("core:news_detail", args=[saved.json()["news_id"]]))
        self.assertTemplateUsed(response, "news/tournaments/fives.html")
        men, women, personal = response.context["groups"]
        self.assertEqual([panel["key"] for panel in women["panels"]], ["qual"])
        self.assertEqual(len(women["panels"][0]["teams"]), 3)
        self.assertEqual([len(panel["teams"]) for panel in personal["panels"]], [20, 15])
        gold = men["panels"][0]["matches"][0]
        self.assertEqual([team["wins"] for team in gold["sides"]], [2, 1])
        self.assertEqual([game["pins"] for game in gold["sides"][0]["series"]], [160, 234, 167])

    def test_rating_scales(self):
        for kind in ("masters", "veterans", "mixed_fours", "baker_fives", "non_rated"):
            self.assertIsNone(rating_points(kind, "male", 1))
        for kind in ("pins_total", "round_robin", "doubles", "mixed_doubles", "triples", "fives"):
            self.assertEqual(rating_points(kind, "male", 1), 20)
            self.assertEqual(rating_points(kind, "female", 2), 9)
            self.assertEqual(rating_points(kind, "male", 25), 1)
        for kind in ("spb_cup", "spb_championship"):
            self.assertEqual(rating_points(kind, "male", 1), 25)
            self.assertEqual(rating_points(kind, "female", 1), 15)
        for kind in ("final_a", "final_b"):
            self.assertEqual([rating_points(kind, "male", p) for p in range(1, 11)], [6,5,4,3,3,3,3,3,2,1])
            self.assertEqual([rating_points(kind, "female", p) for p in range(1, 6)], [4,3,2,1,1])

    def test_mixed_fours_without_roster(self):
        self.event.tournament_type = TournamentType.MIXED_FOURS
        self.event.save()
        team = {"result_no": 7, "team_name": "Команда 7 (Цегельник)"}
        division = {
            "code": "mixed", "title": "Смешанные четвёрки", "team_size": 4,
            "members": [], "teams_without_roster": [team],
            "stages": [{
                "code": "qual", "title": "Квалификация",
                "results": [{"result_no": 7, "stage_place": 1}],
                "team_rounds": [{
                    "result_no": 7, "round_no": 1, "pins_1": 176, "pins_2": 222,
                    "is_bye": True, "points": 6,
                }],
            }],
        }
        payload = {
            "tournament_type": "mixed_fours", "divisions": [division],
            "news": {"title": "Четвёрки", "publish": True}, "dry_run": True,
        }
        preview = self.post(payload)
        self.assertEqual(preview.status_code, 200, preview.content)
        self.assertEqual(preview.json()["created_athlete_names"], [])
        self.no_results()
        division["teams_without_roster"].append(team)
        self.assertEqual(self.post(payload).status_code, 400)
        division["teams_without_roster"].pop()
        payload["dry_run"] = False
        response = self.post(payload)
        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(response.json()["members"], 0)
        self.assertIsNone(Member.objects.get().sportsman_id)
        self.assertFalse(Athlete.objects.exists())
        self.assertFalse(Game.objects.exists())
        self.assertFalse(Rating.objects.exists())
        page = self.client.get(reverse("core:news_detail", args=[response.json()["news_id"]]))
        self.assertContains(page, team["team_name"])
        self.assertContains(page, "Без соперника")
        self.assertContains(page, "6 очков")
        self.assertNotContains(page, 'class="roster"')

    def test_names_without_rosters_rejected_for_individual_event(self):
        self.div["teams_without_roster"] = [{"result_no": 1, "team_name": "Команда 1"}]
        self.assertEqual(self.post().status_code, 400)
        self.no_results()

    def test_unrated_and_team_rounds(self):
        for kind, size in (("mixed_fours", 4), ("baker_fives", 5), ("non_rated", 1)):
            event = Tournament.objects.create(
                year=self.event.year, tournament_type=kind, name=kind,
                starts_on=self.event.starts_on, ends_on=self.event.ends_on, venue="СПб",
            )
            self.url = reverse("import_results", args=[event.pk])
            names = ["Иванов Иван", "Петрова Ольга", "Смирнова Елена", "Кузнецов Максим", "Козлов Илья"]
            team = [
                {"ref": str(i), "name": name, "gender": "female" if i in (2, 3) else "male",
                 "result_no": 1, "slot": i}
                for i, name in enumerate(names[:size], 1)
            ]
            stage = {"code": "final", "title": "Тур", "results": [{"result_no": 1, "final_place": 1}]}
            if size > 1:
                stage["team_rounds"] = [{"result_no": 1, "round_no": 1, "pins_1": 170, "pins_2": 200, "points": 2}]
            else:
                stage["performances"] = [{"ref": "1", "games": [175, 220]}]
            division = {"code": "open", "title": "Общий", "team_size": size, "members": team, "stages": [stage]}
            response = self.post({"tournament_type": kind, "divisions": [division]})
            self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(TeamRound.objects.count(), 2)
        self.assertFalse(Rating.objects.exists())
        self.assertEqual(Athlete.objects.count(), 5)

    def test_personal_only_and_excluded_athlete(self):
        self.event.tournament_type = TournamentType.DOUBLES
        self.event.save()
        payload = example("doubles")
        payload["divisions"][0]["members"][0]["eligible"] = False
        response = self.post(payload)
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual([item["points"] for item in response.json()["ratings"]], [8, 9])
        self.no_results()

    def test_existing_article_protected(self):
        news = News.objects.create(tournament=self.event, title="Авторская новость")
        self.assertEqual(self.post().json()["code"], "news_exists")
        self.assertFalse(Game.objects.exists())
        self.assertFalse(Athlete.objects.exists())
        self.payload.pop("news")
        response = self.post()
        self.assertEqual(response.json()["news_id"], news.pk)
        self.assertEqual(News.objects.get().title, "Авторская новость")

    def test_json_contract_in_docs(self):
        from .result_schema import Report

        self.assertEqual(example("results.schema"), Report.model_json_schema())
        contract = example("results.openapi")
        expected = Report.model_json_schema(ref_template="#/components/schemas/{model}")
        components = contract["components"]["schemas"]
        for name, definition in expected.pop("$defs").items():
            self.assertEqual(components[name], definition)
        self.assertEqual(components["Report"], expected)
