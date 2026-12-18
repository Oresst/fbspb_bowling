from datetime import date

from django.core.management.base import BaseCommand
from django.db import transaction

from apps.core.models import Year
from apps.tournaments.models import State, Tournament, TournamentType


# Даты и форматы демонстрационные. Первые десять строк взяты из макета главной.
EVENTS = [
    ("01-12", "01-12", "Пулковский меридиан 1 тур Р1", TournamentType.PINS_TOTAL),
    ("01-26", "01-26", "ЧСПБ пары смешанные", TournamentType.MIXED_DOUBLES),
    ("01-27", "01-27", "ЧСПБ пары", TournamentType.DOUBLES),
    ("01-28", "01-28", "Финалы пары смешанные/пары", TournamentType.DOUBLES),
    ("02-09", "02-10", "Пулковский меридиан 2 тур Р2", TournamentType.ROUND_ROBIN),
    ("02-24", "02-25", "ЧСПБ команды 3 человека", TournamentType.TRIPLES_CUP),
    ("03-02", "03-02", "Пулковский меридиан 3 этап Р1", TournamentType.PINS_TOTAL),
    ("03-23", "03-23", "Пулковский меридиан 4 тур Р1", TournamentType.PINS_TOTAL),
    ("03-24", "03-24", "Пулковский меридиан финал А", TournamentType.PLAYOFF),
    ("03-30", "03-30", "Пулковский меридиан 5 тур Р1", TournamentType.PINS_TOTAL),
    ("04-18", "04-19", "Весенний кубок", TournamentType.SINGLES_CUP),
    ("05-31", "06-01", "Кубок смешанных пар", TournamentType.MIXED_DOUBLES),
    ("09-12", "09-13", "Открытый турнир троек", TournamentType.TRIPLES_CUP),
    ("11-21", "11-22", "Кубок смешанных четвёрок", TournamentType.MIXED_FOURS),
    ("12-06", "12-06", "Зимний кубок", TournamentType.SINGLES_CUP),
    ("12-19", "12-20", "Финал сезона", TournamentType.PLAYOFF),
]


class Command(BaseCommand):
    help = "Добавляет в локальный календарь опубликованные тестовые турниры за 2026 год."

    @transaction.atomic
    def handle(self, *args, **options):
        year, _ = Year.objects.get_or_create(year=2026)
        created_count = 0
        for start, end, title, kind in EVENTS:
            _, created = Tournament.objects.get_or_create(
                year=year,
                name=f"{title} (тест)",
                starts_on=date.fromisoformat(f"2026-{start}"),
                defaults={
                    "ends_on": date.fromisoformat(f"2026-{end}"),
                    "venue": "Санкт-Петербург",
                    "tournament_type": kind,
                    "state": State.PUBLISHED,
                },
            )
            if created:
                created_count += 1
        self.stdout.write(f"За 2026 год добавлено турниров — {created_count}")
