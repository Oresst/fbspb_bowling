from datetime import date

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.core.models import Year
from apps.tournaments.models import Tournament, TournamentType
from apps.tournaments.result_import import import_report
from apps.tournaments.result_schema import Report


class TriplesTests(TestCase):
    def setUp(self):
        self.event = Tournament.objects.create(
            year=Year.objects.create(year=2026), name="Кубок Санкт-Петербурга — Тройки",
            starts_on=date(2026, 9, 21), ends_on=date(2026, 9, 22), venue="БЦ «Русское Поле»",
            tournament_type=TournamentType.TRIPLES,
        )

    def test_empty_news(self):
        article = self.event.news.create(title=self.event.name, published_at=timezone.now())
        response = self.client.get(reverse("core:news_detail", args=[article.pk]))
        self.assertTemplateUsed(response, "news/tournaments/triples.html")
        self.assertNotContains(response, 'class="stagebar"')
        self.assertNotContains(response, 'class="teamphoto"')

    def test_team_order_and_personal_rating_are_independent(self):
        qual = dict(code="qual", title="Квалификация", results=[], performances=[])
        final = dict(code="final", title="Финалы", results=[], performances=[])
        members = []
        names = ["Алимпиев", "Ландау", "Луговой", "Опарин", "Румянцев", "Водолин"]
        for place, name in enumerate(names, 1):
            number = 1 if place <= 3 else 2
            ref = str(place)
            members.append(dict(ref=ref, name=name, result_no=number, slot=(place-1) % 3 + 1, gender="male"))
            games = [200 - place] * 6
            if place == 1:
                games[0] = 300
            qual["performances"].append(dict(ref=ref, games=games, personal_place=place))
            final["performances"].append(dict(ref=ref, games=[180 if number == 1 else 200]))
        for number in (1, 2):
            qual["results"].append(dict(result_no=number, stage_place=number, next_stage="final"))
            final["results"].append(dict(
                result_no=number, match_no=1, side=number, match_kind="gold",
                final_place=3 - number, official_average=195.79 if number == 1 else 196.5,
            ))
        members.append(dict(ref="solo", name="Васильев", gender="male"))
        qual["performances"].append(dict(ref="solo", games=[150] * 6, personal_place=7))
        report = Report(
            tournament_type="triples", news={"title": self.event.name, "publish": True},
            divisions=[dict(code="men", title="Мужчины", team_size=3, members=members, stages=[qual, final])],
        )
        saved = import_report(self.event.pk, report)
        response = self.client.get(reverse("core:news_detail", args=[saved["news_id"]]))
        final_panel, qualification = response.context["groups"][0]["panels"]
        match = final_panel["matches"][0]
        self.assertEqual(match["sides"][0]["number"], 2)
        self.assertEqual(match["difference"], 60)
        self.assertContains(response, "195,79")
        team = qualification["teams"][0]
        self.assertEqual(team["games"], [695, 594, 594, 594, 594, 594])
        self.assertContains(response, 'class="perfect"')
        self.assertContains(response, team["people"][0]["profile"])
        self.assertEqual(self.event.rating_set.get(sportsman__name="Алимпиев").points, 20)
        self.assertContains(response, "Личные результаты")
        personal = response.context["groups"][1]["panels"][0]
        self.assertEqual(personal["key"], "male")
        self.assertEqual(personal["unpaired"], 1)
        self.assertEqual(len(qualification["teams"]), 2)
        self.assertEqual([row["seed"] for row in personal["teams"]], list(range(1, 8)))
        leader = personal["teams"][0]
        self.assertEqual(leader["games"], [300, 199, 199, 199, 199, 199])
        self.assertEqual(leader["total"], 1295)
        self.assertEqual(personal["teams"][-1]["people"][0]["name"], "Васильев")

    def test_mixed_triples_with_separate_personal_standings(self):
        members = []
        performances = []
        for slot, gender in enumerate(("male", "male", "female"), 1):
            members.append(dict(
                ref=str(slot), name=("Петров Алексей", "Сидоров Роман", "Иванова Анна")[slot - 1], result_no=1, slot=slot, gender=gender,
            ))
            performances.append(dict(
                ref=str(slot), games=[200 - slot] * 6, personal_place=1 if slot == 3 else slot,
            ))
        qualification = dict(
            code="qual", title="Квалификация", performances=performances,
            results=[dict(result_no=1, stage_place=1, final_place=1)],
        )
        report = Report(
            tournament_type="triples",
            news={"title": "Кубок Санкт-Петербурга — Смешанные тройки", "publish": True},
            divisions=[dict(
                code="mixed", title="Смешанные тройки", team_size=3,
                members=members, stages=[qualification],
            )],
        )
        saved = import_report(self.event.pk, report)
        response = self.client.get(reverse("core:news_detail", args=[saved["news_id"]]))
        teams, personal = response.context["groups"]
        self.assertEqual(response.context["stamp"], "Смешанные тройки")
        self.assertEqual(response.context["headline"], "Кубок Санкт-Петербурга")
        self.assertIsNone(teams["gender"])
        self.assertEqual(len(teams["panels"][0]["teams"]), 1)
        self.assertEqual([(p["key"], len(p["teams"])) for p in personal["panels"]], [("male", 2), ("female", 1)])
