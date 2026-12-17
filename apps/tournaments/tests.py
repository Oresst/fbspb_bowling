from datetime import date

from django.db import IntegrityError, transaction
from django.test import TestCase

from apps.athletes.models import Athlete, Rating
from apps.core.models import Year
from apps.documents.models import Document
from apps.news.models import News

from .models import (
    Division, Game, Member, PersonalResult, Stage, StageResult, TeamRound,
    Tournament, TournamentType,
)


class TournamentTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.year = Year.objects.create(year=2026)
        cls.event = Tournament.objects.create(
            year=cls.year, name="Кубок", tournament_type=TournamentType.DOUBLES,
            starts_on=date(2026, 1, 1), ends_on=date(2026, 1, 2), venue="СПб",
        )
        cls.division = dict(tournament=cls.event, div="men")
        Division.objects.create(**cls.division, team_size=2, title="Пары", position=1)
        Stage.objects.create(**cls.division, code="qual", title="Квалификация", position=1)
        cls.stage = dict(**cls.division, stage_code="qual")
        cls.athlete = Athlete.objects.create(name="Иванов Иван", gender=Athlete.Gender.MALE)
        cls.member = Member.objects.create(**cls.division, sportsman=cls.athlete)

    def test_personal_only(self):
        game = Game.objects.create(**self.stage, member=self.member, game_no=1, pins=300)
        PersonalResult.objects.create(**self.stage, member=self.member, place=1)
        self.assertTrue(self.member.personal_only)
        self.assertEqual(game.roster_key, 0)
        self.assertEqual(self.member.games.get(pk=(self.member.id, "qual", 1)).pins, 300)
        self.assertFalse(StageResult.objects.exists())
        StageResult.objects.create(**self.stage, result_no=1)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Game.objects.filter(pk=game.pk).update(result_no=1)

    def test_scores(self):
        result = StageResult.objects.create(**self.stage, result_no=1, roll_off="9 X 9 8", series_score="1.5")
        for change in (dict(roll_off="10"), dict(match_no=1), dict(next_stage="qual")):
            with self.subTest(change=change), self.assertRaises(IntegrityError), transaction.atomic():
                StageResult.objects.filter(pk=result.pk).update(**change)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Game.objects.create(**self.stage, member=self.member, game_no=1, pins=301)

    def test_team_bye(self):
        StageResult.objects.create(**self.stage, result_no=1)
        bye = TeamRound.objects.create(**self.stage, result_no=1, round_no=1, pins_1=200, pins_2=210, is_bye=True)
        with self.assertRaises(IntegrityError), transaction.atomic():
            TeamRound.objects.filter(pk=bye.pk).update(points=0)

    def test_rating_year(self):
        other = Year.objects.create(year=2025)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Rating.objects.create(year=other, tournament=self.event, sportsman=self.athlete, points=5)

    def test_media_and_ordinary_news(self):
        self.assertIsNone(News.objects.create(title="Новость").tournament)
        Document.objects.create(year=self.year, type="regulation", title="Регламент",
                                file_key="documents/1.pdf", filename="Регламент.pdf")
        with self.assertRaises(IntegrityError), transaction.atomic():
            Tournament.objects.filter(pk=self.event.pk).update(pdf_key="protocols/1.pdf")
        Tournament.objects.filter(pk=self.event.pk).update(pdf_key="protocols/1.pdf", pdf_filename="Кубок.pdf")
