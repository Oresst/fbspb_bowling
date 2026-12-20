from datetime import date

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.core.models import Year
from apps.tournaments.models import Tournament, TournamentType
from apps.tournaments.result_import import import_report
from apps.tournaments.result_schema import Report


def division(code, title, gender, stage, names):
    """Собирает две пары с одинаковыми номерами в разных зачётах."""
    qual = dict(code="qual", title="Квалификация", results=[], performances=[])
    playoff = dict(code=stage, title="Плей-офф", results=[], performances=[])
    members = []
    for number, pair in enumerate(names, 1):
        qual["results"].append(dict(result_no=number, stage_place=number, next_stage=stage))
        playoff["results"].append(dict(
            result_no=number, match_no=1, side=number, match_kind="regular",
            outcome="won" if number == 1 else "lost",
        ))
        for slot, name in enumerate(pair, 1):
            ref = f"{code}_{number}_{slot}"
            place = (number - 1) * 2 + slot
            members.append(dict(ref=ref, name=name, gender=gender, result_no=number, slot=slot))
            qual["performances"].append(dict(ref=ref, games=[200 - place] * 6, personal_place=place))
            playoff["performances"].append(dict(ref=ref, games=[180 - place]))
    return dict(code=code, title=title, team_size=2, members=members, stages=[qual, playoff])


class DoublesTests(TestCase):
    def setUp(self):
        self.event = Tournament.objects.create(
            year=Year.objects.create(year=2026), name="Чемпионат Санкт-Петербурга — Пары",
            starts_on=date(2026, 1, 27), ends_on=date(2026, 1, 28), venue="БЦ «Русское Поле»",
            tournament_type=TournamentType.DOUBLES,
        )

    def test_links_between_published_pairs_news(self):
        article = self.event.news.create(title=self.event.name, published_at=timezone.now())
        url = reverse("core:news_detail", args=[article.pk])
        response = self.client.get(url)
        self.assertTemplateUsed(response, "news/tournaments/doubles.html")
        self.assertNotContains(response, 'class="stagebar"')
        self.assertNotContains(response, "Смешанные пары →")
        mixed = Tournament.objects.create(
            year=self.event.year, name="Смешанные пары", tournament_type=TournamentType.MIXED_DOUBLES,
            starts_on=self.event.starts_on, ends_on=self.event.ends_on, venue=self.event.venue,
        )
        other = mixed.news.create(title=mixed.name, published_at=timezone.now())
        other_url = reverse("core:news_detail", args=[other.pk])
        self.assertContains(self.client.get(url), f'href="{other_url}">Смешанные пары →')
        self.assertContains(self.client.get(other_url), f'href="{url}">Мужские и женские пары →')

    def test_separate_playoffs_and_personal_results(self):
        men = division("men", "Мужчины", "male", "first", (("Максим", "Дмитрий"), ("Олег", "Игорь")))
        women = division("women", "Женщины", "female", "semi", (("Алина", "Светлана"), ("Ксения", "Екатерина")))
        women["members"].append(dict(ref="solo", name="Наталья", gender="female"))
        women["stages"][0]["performances"].append(dict(ref="solo", games=[160] * 6, personal_place=5))
        report = Report(
            tournament_type="doubles", news={"title": self.event.name, "publish": True},
            divisions=[men, women],
        )
        saved = import_report(self.event.pk, report)
        response = self.client.get(reverse("core:news_detail", args=[saved["news_id"]]))
        self.assertContains(response, 'class="qtitle" aria-expanded="false"', count=13)
        self.assertContains(response, 'class="qbody" hidden', count=13)
        male, female, personal = response.context["groups"]
        self.assertEqual([panel["key"] for panel in male["panels"]], ["first", "qual"])
        self.assertEqual([panel["key"] for panel in female["panels"]], ["semi", "qual"])
        self.assertEqual(female["panels"][1]["qualified"], 2)
        self.assertEqual(female["panels"][1]["teams"][0]["people"][0]["name"], "Алина")
        self.assertEqual([len(panel["teams"]) for panel in personal["panels"]], [4, 5])
        self.assertEqual(personal["panels"][1]["unpaired"], 1)
