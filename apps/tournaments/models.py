from django.db import models
from django.db.models import F, Q
from django.db.models.functions import Coalesce

from apps.core.storage import MediaFileField, protocol_path
from apps.documents.models import DocumentType


class TournamentType(models.TextChoices):
    PINS_TOTAL = "pins_total", "ПМ 6 игр"
    ROUND_ROBIN = "round_robin", "ПМ раунд робин"
    FINAL_A = "final_a", "Финал А"
    FINAL_B = "final_b", "финал Б"

    SPB_CUP = "spb_cup", "Кубок СПБ"
    SPB_CHAMPIONSHIP = "spb_championship", "Чемпионат СПБ"

    DOUBLES = "doubles", "Пары"
    MIXED_DOUBLES = "mixed_doubles", "Смешанные пары"
    TRIPLES = "triples", "Тройки"

    MIXED_FOURS = "mixed_fours", "Смешанные четвёрки"
    FIVES = "fives", "Пятёрки"
    BAKER_FIVES = "baker_fives", "Команды по 5 человек (Бейкер)"

    VETERANS = "veterans", "Первенство ветеранов"
    MASTERS = "masters", "Мастерс"
    NON_RATED = "non_rated", "Без рейтинга"


class Calendar(models.Model):
    year = models.ForeignKey("core.Year", models.PROTECT, db_index=False, verbose_name="Год")
    name = models.TextField("Название")
    starts_on = models.DateField("Начало")
    ends_on = models.DateField("Окончание")
    venue = models.TextField("Место проведения")
    regulation = models.ForeignKey(
        "documents.Document",
        on_delete=models.PROTECT,
        verbose_name="Регламент",
        related_name="calendar_entries",
        limit_choices_to={"type": DocumentType.REGULATION},
        blank=True,
        null=True,
    )

    class Meta:
        verbose_name = "событие календаря"
        verbose_name_plural = "Календарь"
        db_table = "calendar"
        indexes = [models.Index(fields=["year", "starts_on"], name="calendar_year_start")]
        constraints = [
            models.CheckConstraint(
                condition=Q(ends_on__gte=F("starts_on")),
                name="calendar_dates",
                violation_error_message="Дата окончания раньше даты начала.",
            ),
        ]

    def __str__(self):
        return self.name


class Tournament(models.Model):
    year = models.ForeignKey("core.Year", models.PROTECT, db_index=False, verbose_name="Год")
    name = models.TextField("Название")
    short_name = models.CharField("Короткое название", max_length=32, blank=True, default="", db_default="",
                                  help_text="Для таблицы рейтинга и графиков, например ПМ-10.")
    tournament_type = models.TextField("Формат", choices=TournamentType)
    starts_on = models.DateField("Начало")
    ends_on = models.DateField("Окончание")
    venue = models.TextField("Место проведения")
    pdf_key = MediaFileField("Результаты PDF",
        upload_to=protocol_path, original_name="pdf_filename", null=True, blank=True,
    )
    pdf_filename = models.TextField("Имя PDF", null=True, blank=True)

    class Meta:
        verbose_name = "турнир"
        verbose_name_plural = "Турниры"
        db_table = "tournament"
        indexes = [
            models.Index(fields=["starts_on", "ends_on"], name="tournament_calendar"),
            models.Index(fields=["year", "starts_on"], name="tournament_year"),
        ]
        constraints = [
            models.UniqueConstraint(fields=["id", "year"], name="tournament_id_year"),
            models.CheckConstraint(condition=Q(tournament_type__in=TournamentType.values), name="tournament_type"),
            models.CheckConstraint(condition=Q(ends_on__gte=F("starts_on")), name="tournament_dates"),
            models.CheckConstraint(
                condition=Q(pdf_key__isnull=True, pdf_filename__isnull=True)
                | (Q(pdf_key__isnull=False, pdf_filename__isnull=False) & ~Q(pdf_key="") & ~Q(pdf_filename="")),
                name="tournament_pdf_pair",
            ),
        ]

    def validate_constraints(self, exclude=None):
        # Django treats an empty FieldFile as non-NULL in an isnull lookup.
        # The empty pair is valid and is stored as two SQL NULLs.
        if not self.pdf_key and self.pdf_filename is None:
            exclude = {*exclude, "pdf_key"} if exclude else {"pdf_key"}
        super().validate_constraints(exclude=exclude)

    def __str__(self):
        return self.name


class Division(models.Model):
    pk = models.CompositePrimaryKey("tournament_id", "div")
    tournament = models.ForeignKey(Tournament, models.PROTECT, related_name="divisions", db_index=False, verbose_name="Турнир")
    div = models.TextField("Код зачёта")
    title = models.TextField("Название")
    team_size = models.SmallIntegerField("Размер команды")
    position = models.IntegerField("Порядок")

    class Meta:
        verbose_name = "зачёт"
        verbose_name_plural = "Зачёты"
        db_table = "division"
        constraints = [
            models.UniqueConstraint(fields=["tournament", "position"], name="division_position"),
            models.CheckConstraint(condition=Q(team_size__gt=0), name="division_size"),
        ]

    def __str__(self):
        return self.title


class DivisionEntry(models.Model):
    # The composite foreign keys are enforced by the PostgreSQL migration.
    tournament = models.ForeignKey(Tournament, models.PROTECT, db_constraint=False, db_index=False, verbose_name="Турнир")
    div = models.TextField("Код зачёта")

    class Meta:
        abstract = True


class Member(DivisionEntry):
    sportsman = models.ForeignKey(
        "athletes.Athlete", models.PROTECT, related_name="memberships", db_index=False,
        null=True, blank=True, verbose_name="Спортсмен",
    )
    grade = models.TextField("Разряд", null=True, blank=True)
    result_no = models.IntegerField("№ результата", null=True, blank=True)
    team_name = models.TextField("Команда", null=True, blank=True)
    slot = models.SmallIntegerField("Позиция в команде", null=True, blank=True)
    roster_key = models.GeneratedField(
        expression=Coalesce("result_no", 0), output_field=models.IntegerField(), db_persist=True,
    )

    def __str__(self):
        return f"{self.sportsman or self.team_name} · {self.div}"

    @property
    def personal_only(self):
        return self.result_no is None

    class Meta:
        verbose_name = "участник"
        verbose_name_plural = "Участники"
        db_table = "member"
        indexes = [models.Index(fields=["sportsman", "tournament"], name="member_profile")]
        constraints = [
            models.UniqueConstraint(fields=["tournament", "div", "result_no", "slot"], name="member_slot"),
            models.UniqueConstraint(fields=["tournament", "div", "sportsman"], name="member_athlete"),
            models.UniqueConstraint(
                fields=["tournament", "div", "result_no"], condition=Q(sportsman__isnull=True),
                name="member_team_without_roster",
            ),
            models.UniqueConstraint(fields=["id", "tournament", "div", "roster_key"], name="member_roster"),
            models.UniqueConstraint(fields=["id", "tournament", "div"], name="member_division"),
            models.CheckConstraint(
                condition=Q(sportsman__isnull=False) & (
                    Q(result_no__isnull=True, slot__isnull=True, team_name__isnull=True)
                    | Q(result_no__isnull=False, slot__isnull=False, result_no__gt=0, slot__gt=0)
                ) | Q(
                    sportsman__isnull=True, result_no__isnull=False, result_no__gt=0,
                    slot__isnull=True, grade__isnull=True, team_name__isnull=False, team_name__regex=r"\S",
                ),
                name="member_slot_pair",
            ),
        ]


class Stage(DivisionEntry):
    pk = models.CompositePrimaryKey("tournament_id", "div", "code")
    code = models.TextField("Код этапа")
    title = models.TextField("Название")
    position = models.IntegerField("Порядок")

    class Meta:
        verbose_name = "этап"
        verbose_name_plural = "Этапы"
        db_table = "stage"
        constraints = [
            models.UniqueConstraint(fields=["tournament", "div", "position"], name="stage_position"),
        ]

    def __str__(self):
        return self.title


class StageEntry(DivisionEntry):
    stage_code = models.TextField("Этап")

    class Meta:
        abstract = True


class MatchKind(models.TextChoices):
    REGULAR = "regular", "Обычный"
    GOLD = "gold", "За золото"
    BRONZE = "bronze", "За бронзу"


class Outcome(models.TextChoices):
    WON = "won", "Победа"
    LOST = "lost", "Поражение"
    DRAW = "draw", "Ничья"
    ADVANCED = "advanced", "Прошёл дальше"
    OUT = "out", "Выбыл"


class Status(models.TextChoices):
    PLAYED = "played", "Сыграно"
    DNS = "dns", "Не стартовал"
    WITHDRAWN = "withdrawn", "Снялся"
    DISQUALIFIED = "disqualified", "Дисквалификация"
    UNKNOWN = "unknown", "Неизвестно"


class StageResult(StageEntry):
    pk = models.CompositePrimaryKey("tournament_id", "div", "stage_code", "result_no")
    result_no = models.IntegerField("№ результата")
    source_page = models.IntegerField("Страница протокола", null=True, blank=True)
    final_place = models.IntegerField("Итоговое место", null=True, blank=True)
    award_points = models.DecimalField("Баллы этапа", max_digits=10, decimal_places=2, null=True, blank=True)
    official_average = models.DecimalField("Среднее по протоколу", max_digits=6, decimal_places=2, null=True, blank=True)
    match_no = models.IntegerField("№ матча", null=True, blank=True)
    match_kind = models.TextField("Тип матча", choices=MatchKind, null=True, blank=True)
    side = models.SmallIntegerField("Сторона", null=True, blank=True)
    stage_place = models.IntegerField("Место на этапе", null=True, blank=True)
    outcome = models.TextField("Исход", choices=Outcome, null=True, blank=True)
    status = models.TextField("Статус", choices=Status, default=Status.PLAYED, db_default="played")
    carry_pins = models.PositiveIntegerField("Перенос кеглей", default=0, db_default=0)
    official_total = models.PositiveIntegerField("Сумма по протоколу", null=True, blank=True)
    next_stage = models.TextField("Следующий этап", null=True, blank=True)
    series_score = models.DecimalField("Счёт серии", max_digits=6, decimal_places=2, null=True, blank=True)
    roll_off = models.TextField("Ролл-офф", null=True, blank=True)

    class Meta:
        verbose_name = "результат этапа"
        verbose_name_plural = "Результаты этапов"
        db_table = "stage_result"
        constraints = [
            models.UniqueConstraint(fields=["tournament", "div", "stage_code", "match_no", "side"], name="match_side"),
            models.UniqueConstraint(fields=["tournament", "div", "result_no"],
                                    condition=Q(final_place__isnull=False), name="one_final_place"),
            models.CheckConstraint(condition=Q(result_no__gt=0, source_page__gt=0, final_place__gt=0,
                                               stage_place__gt=0, series_score__gte=0), name="result_numbers"),
            models.CheckConstraint(condition=Q(outcome__in=Outcome.values), name="result_outcome"),
            models.CheckConstraint(condition=Q(status__in=Status.values), name="result_status"),
            models.CheckConstraint(condition=Q(roll_off__regex="^[0-9X]( [0-9X])*$"), name="result_roll_off"),
            models.CheckConstraint(condition=~Q(next_stage=F("stage_code")), name="result_next_stage"),
            models.CheckConstraint(
                condition=Q(match_no__isnull=True, match_kind__isnull=True, side__isnull=True)
                | Q(match_no__isnull=False, match_kind__isnull=False, side__isnull=False,
                    match_no__gt=0, match_kind__in=MatchKind.values, side__in=[1, 2]),
                name="result_match",
            ),
        ]


class Game(StageEntry):
    pk = models.CompositePrimaryKey("member_id", "stage_code", "game_no")
    member = models.ForeignKey(Member, models.PROTECT, related_name="games", db_constraint=False, db_index=False, verbose_name="Участник")
    result_no = models.IntegerField("№ результата", null=True, blank=True)
    roster_key = models.GeneratedField(
        expression=Coalesce("result_no", 0), output_field=models.IntegerField(), db_persist=True,
    )
    block_no = models.SmallIntegerField("Блок", default=1, db_default=1)
    game_no = models.SmallIntegerField("№ партии")
    pins = models.SmallIntegerField("Кегли")
    bonus = models.IntegerField("Бонус", default=0, db_default=0)

    class Meta:
        verbose_name = "партия"
        verbose_name_plural = "Партии"
        db_table = "game"
        indexes = [models.Index(fields=["tournament", "div", "stage_code", "result_no"], name="games_by_stage")]
        constraints = [
            models.CheckConstraint(condition=Q(result_no__gt=0, block_no__gt=0, game_no__gt=0,
                                               pins__range=(0, 300)), name="game_numbers"),
        ]


class PersonalResult(StageEntry):
    pk = models.CompositePrimaryKey("member_id", "stage_code")
    member = models.ForeignKey(Member, models.PROTECT, related_name="personal_results", db_constraint=False, db_index=False, verbose_name="Участник")
    place = models.IntegerField("Место", null=True, blank=True)
    official_total = models.PositiveIntegerField("Сумма по протоколу", null=True, blank=True)
    source_page = models.IntegerField("Страница протокола", null=True, blank=True)

    class Meta:
        verbose_name = "личный результат"
        verbose_name_plural = "Личные результаты"
        db_table = "personal_result"
        constraints = [
            models.CheckConstraint(condition=Q(place__gt=0, source_page__gt=0), name="personal_numbers"),
        ]


class TeamRound(StageEntry):
    pk = models.CompositePrimaryKey("tournament_id", "div", "stage_code", "result_no", "round_no")
    result_no = models.IntegerField("№ результата")
    round_no = models.SmallIntegerField("№ тура")
    pins_1 = models.SmallIntegerField("Первая партия")
    pins_2 = models.SmallIntegerField("Вторая партия")
    pins_3 = models.SmallIntegerField("Третья партия", null=True, blank=True)
    points = models.DecimalField("Очки", max_digits=6, decimal_places=2, null=True, blank=True)
    is_bye = models.BooleanField("Без соперника", default=False, db_default=False)

    class Meta:
        verbose_name = "командный тур"
        verbose_name_plural = "Командные туры"
        db_table = "team_round"
        constraints = [
            models.CheckConstraint(condition=Q(pins_3__range=(0, 300)), name="round_third_game"),
            models.CheckConstraint(condition=Q(round_no__gt=0, pins_1__range=(0, 300),
                                               pins_2__range=(0, 300), points__gte=0), name="round_numbers"),
            models.CheckConstraint(
                condition=Q(is_bye=False) | Q(points__isnull=True) | Q(points__gt=0), name="round_bye",
            ),
        ]
