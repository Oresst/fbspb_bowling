from datetime import date

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.core.models import Year
from apps.tournaments.models import Tournament, TournamentType
from apps.tournaments.result_import import import_report
from apps.tournaments.result_schema import Report


class MixedDoublesTests(TestCase):
    def setUp(self):
        self.event = Tournament.objects.create(
            year=Year.objects.create(year=2026), name="Чемпионат Санкт-Петербурга — Смешанные пары",
            starts_on=date(2026, 1, 26), ends_on=date(2026, 1, 28), venue="БЦ «Русское Поле»",
            tournament_type=TournamentType.MIXED_DOUBLES,
        )

    def test_empty_news(self):
        article = self.event.news.create(title=self.event.name, published_at=timezone.now())
        response = self.client.get(reverse("core:news_detail", args=[article.pk]))
        self.assertTemplateUsed(response, "news/tournaments/mixed_doubles.html")
        self.assertNotContains(response, 'class="stagebar"')
        self.assertNotContains(response, "Мужские и женские пары")

    def test_personal_results_include_players_without_pair(self):
        qual = dict(code="qual", title="Квалификация", results=[], performances=[])
        first = dict(code="first", title="1/8 финала", results=[], performances=[])
        members = []
        for number, pair in enumerate((("Полина", "Виталий"), ("Анастасия", "Дмитрий")), 1):
            qual["results"].append(dict(result_no=number, stage_place=number, next_stage="first"))
            first["results"].append(dict(
                result_no=number, match_no=1, side=number, match_kind="regular",
                outcome="won" if number == 2 else "lost",
            ))
            for slot, name in enumerate(pair, 1):
                ref = f"p{number}_{slot}"
                members.append(dict(
                    ref=ref, name=name, result_no=number, slot=slot, gender="female" if slot == 1 else "male",
                ))
                qual["performances"].append(dict(ref=ref, games=[200 - number] * 6, personal_place=number + slot - 1))
                first["performances"].append(dict(ref=ref, games=[180 if number == 1 else 200]))
        members.append(dict(ref="solo", name="Геннадий", gender="male"))
        qual["performances"].append(dict(ref="solo", games=[210] * 6, personal_place=1))
        report = Report(
            tournament_type="mixed_doubles", news={"title": self.event.name, "publish": True},
            divisions=[dict(code="mixed", title="Пары", team_size=2, members=members, stages=[qual, first])],
        )
        saved = import_report(self.event.pk, report)
        response = self.client.get(reverse("core:news_detail", args=[saved["news_id"]]))
        pairs, personal = response.context["groups"]
        matches, qualification = pairs["panels"]
        self.assertEqual(matches["key"], "first")
        self.assertEqual(matches["matches"][0]["difference"], 40)
        self.assertEqual(qualification["qualified"], 2)
        self.assertEqual(qualification["teams"][0]["games"], [398] * 6)
        men, women = personal["panels"]
        self.assertEqual(men["unpaired"], 1)
        self.assertEqual(men["teams"][0]["people"][0]["name"], "Геннадий")
        self.assertEqual(len(women["teams"]), 2)
        self.assertEqual(self.event.rating_set.get(sportsman__name="Геннадий").points, 20)
