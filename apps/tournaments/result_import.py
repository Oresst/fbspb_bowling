from collections import defaultdict

from django.db import connection, transaction
from django.utils import timezone

from apps.athletes.models import Rating
from apps.news.models import News

from .athlete_matching import resolve_members
from .models import (
    Division, Game, Member, PersonalResult, Stage, StageResult, Status, TeamRound,
    Tournament, TournamentType as Type,
)
from .result_schema import GameInput
from .scoring import PERSONAL, UNRATED, rating_points


TEAM_SIZES = {Type.DOUBLES: 2, Type.MIXED_DOUBLES: 2, Type.TRIPLES: 3, Type.MIXED_FOURS: 4,
              Type.FIVES: 5, Type.BAKER_FIVES: 5}


class Conflict(Exception):
    def __init__(self, code, message, **details):
        self.body = {"code": code, "error": message, **details}
        super().__init__(message)


def unique(values, label):
    items = list(values)
    if len(items) != len(set(items)):
        raise ValueError(f"Повторяется {label}.")

    return set(items)


def check_fives(stage, matches):
    """Проверяет командные серии до двух побед отдельно от личной квалификации."""
    if stage.code == "qual":
        if matches or stage.team_rounds or any(len(line.games) != 6 for line in stage.performances):
            raise ValueError("В квалификации пятёрок нужны шесть личных партий.")
        return
    if stage.code not in ("semi", "final") or not matches:
        raise ValueError("Для плей-офф пятёрок укажите матчи semi или final.")
    rounds = {row.result_no: row for row in stage.team_rounds}
    if stage.performances or len(rounds) != len(stage.team_rounds) or len(stage.results) != 2 * len(matches):
        raise ValueError("В плей-офф пятёрок нужна одна командная серия на каждую сторону матча.")
    for pair in matches.values():
        games = []
        for result in pair:
            row = rounds.get(result.result_no)
            if not row or row.round_no != 1 or row.is_bye:
                raise ValueError("Для каждой пятёрки укажите командные партии матча.")
            games.append([row.pins_1, row.pins_2, row.pins_3])
        wins = [0, 0]
        for left, right in zip(*games):
            if left is None and right is None:
                break
            if left is None or right is None or left == right or 2 in wins:
                raise ValueError("Проверьте партии серии пятёрок до двух побед.")
            winner = 0 if left > right else 1
            wins[winner] += 1
        for result, score in zip(pair, wins):
            outcome = "won" if score == 2 else "lost"
            if 2 not in wins or result.series_score != score or result.outcome != outcome:
                raise ValueError("Счёт серии пятёрок не совпадает с результатами партий.")


def check_division(division, kind, year):
    """Проверяет ссылки на участников, слоты, этапы и места до записи."""
    if kind != Type.NON_RATED and division.team_size != TEAM_SIZES.get(kind, 1):
        raise ValueError(f"{division.code}: неверный размер команды для {kind}.")

    if not division.members and not division.teams_without_roster:
        raise ValueError(f"{division.code}: укажите участников или команды.")

    if division.teams_without_roster and kind != Type.MIXED_FOURS:
        raise ValueError("Команды без состава допустимы только для смешанных четвёрок.")

    named_teams = unique((team.result_no for team in division.teams_without_roster), "номер команды")
    unique((person.ref for person in division.members), "ref")
    people = {person.ref: person for person in division.members}
    slots = defaultdict(set)
    for person in division.members:
        if person.result_no is None:
            if kind not in PERSONAL and kind != Type.NON_RATED:
                raise ValueError(f"{person.ref}: требуется result_no.")
            continue
        if division.team_size == 1 and person.slot is None:
            person.slot = 1
        if not person.slot or person.slot > division.team_size or person.slot in slots[person.result_no]:
            raise ValueError(f"{person.ref}: проверьте slot.")
        slots[person.result_no].add(person.slot)
    if kind != Type.NON_RATED and any(len(team) != division.team_size for team in slots.values()):
        raise ValueError(f"{division.code}: неполный состав команды.")
    stages = unique((stage.code for stage in division.stages), "код этапа")
    final_places = {}
    personal_places = {}
    disqualified = set()
    if named_teams.intersection(slots):
        raise ValueError("У команды уже указан состав.")
    team_numbers = set(slots) | named_teams
    referenced = set()
    for stage in division.stages:
        if not (stage.performances or stage.results or stage.team_rounds):
            raise ValueError(f"{stage.code}: пустой этап.")
        numbers = unique((row.result_no for row in stage.results), "номер результата на этапе")
        referenced.update(numbers)
        if not numbers.issubset(team_numbers):
            raise ValueError(f"{stage.code}: результат без участника.")
        matches = defaultdict(list)
        for result in stage.results:
            if result.next_stage and (result.next_stage == stage.code or result.next_stage not in stages):
                raise ValueError(f"{stage.code}: некорректный next_stage.")
            if result.match_no:
                matches[result.match_no].append(result)
            if result.final_place:
                if result.result_no in final_places:
                    raise ValueError("Итоговое место указывается один раз за турнир.")
                final_places[result.result_no] = result.final_place
            if result.status == Status.DISQUALIFIED:
                disqualified.add(result.result_no)
        for pair in matches.values():
            if len(pair) != 2 or {row.side for row in pair} != {1, 2} or pair[0].match_kind != pair[1].match_kind:
                raise ValueError(f"{stage.code}: нужны две стороны одного матча.")
        unique((line.ref for line in stage.performances), "участник на этапе")
        if kind == Type.FIVES:
            check_fives(stage, matches)
        elif any(row.pins_3 is not None for row in stage.team_rounds):
            raise ValueError("Третья командная партия предусмотрена только для пятёрок.")
        if kind == Type.VETERANS and matches:
            # В сетке ветеранов счёт матча — результат единственной партии.
            counts = {
                people[line.ref].result_no: len(line.games)
                for line in stage.performances if line.ref in people
            }
            for result in stage.results:
                if result.match_no and counts.get(result.result_no) != 1:
                    raise ValueError(f"{stage.code}: в матче ветеранов нужна одна игра на спортсмена.")
        for line in stage.performances:
            if kind in (Type.MIXED_FOURS, Type.BAKER_FIVES) and line.games:
                raise ValueError("Командные партии передавайте в team_rounds.")
            member = people.get(line.ref)
            if not member or (member.result_no and member.result_no not in numbers):
                raise ValueError(f"{stage.code}: для {line.ref} нет участника или результата на этапе.")
            if not line.games and not line.personal_place:
                raise ValueError(f"{line.ref}: пустой список партий без личного места.")
            if line.personal_place:
                if line.ref in personal_places and kind in PERSONAL:
                    raise ValueError(f"{line.ref}: укажите одно место личного зачёта.")
                personal_places[line.ref] = line.personal_place
        unique(((row.result_no, row.round_no) for row in stage.team_rounds), "тур команды")
        for row in stage.team_rounds:
            invalid_bye = row.is_bye and row.points is not None and (kind != Type.MIXED_FOURS or row.points <= 0)
            if row.result_no not in numbers or invalid_bye:
                raise ValueError(f"{stage.code}: неверный результат командного тура.")

    if team_numbers != referenced:
        raise ValueError(f"{division.code}: не у всех участников есть результаты.")
    awards = {}
    for member in division.members:
        if kind in UNRATED or not member.eligible or member.result_no in disqualified:
            continue
        place = personal_places.get(member.ref) if kind in PERSONAL else final_places.get(member.result_no)
        if not place:
            field = "personal_place" if kind in PERSONAL else "final_place"
            raise ValueError(f"{division.code}/{member.ref}: для расчёта рейтинга нужен {field}.")
        awards[member.ref] = rating_points(kind, member.gender, place, year=year)
    return awards


def save_stage(base, stage, roster):
    """Пишет исходные партии отдельно от бонусов и итоговых сумм."""
    params = dict(base, stage_code=stage.code)
    StageResult.objects.bulk_create([
        StageResult(**params, **result.model_dump()) for result in stage.results
    ])

    games = []
    personal = []
    for line in stage.performances:
        member = roster[line.ref]
        if line.personal_place or line.official_total is not None:
            personal.append(PersonalResult(
                **params, member=member, place=line.personal_place,
                official_total=line.official_total, source_page=line.source_page,
            ))

        for index, game in enumerate(line.games, 1):
            values = game.model_dump() if isinstance(game, GameInput) else {"pins": game}
            games.append(Game(**params, member=member, game_no=index, result_no=member.result_no, **values))

    Game.objects.bulk_create(games, batch_size=500)
    PersonalResult.objects.bulk_create(personal)
    TeamRound.objects.bulk_create([TeamRound(**params, **row.model_dump()) for row in stage.team_rounds])

    return len(games)


def save_news(event, news):
    """Не изменяет редакционный текст и статус уже созданной публикации."""
    existing = News.objects.filter(tournament=event).first()
    if existing:
        if news:
            raise Conflict("news_exists", "Новость уже существует. Уберите поле news.", news_id=existing.pk)
        return existing
    return News.objects.create(
        tournament=event, title=news.title if news else event.name,
        short_description=(news.short_description or "") if news else "",
        description=(news.description or "") if news else "",
        published_at=timezone.now() if news and news.publish else None,
    )


@transaction.atomic
def import_report(tournament_id, report):
    """Сохраняет весь протокол либо откатывает все изменения, включая новых спортсменов."""
    event = Tournament.objects.select_for_update().get(pk=tournament_id)
    if event.tournament_type != report.tournament_type:
        raise Conflict("type_mismatch", "Тип турнира не совпадает с БД.", expected=event.tournament_type)

    if event.divisions.exists() or event.rating_set.exists():
        raise Conflict("already_imported", "У турнира уже есть результаты. Данные не изменены.")

    unique((division.code for division in report.divisions), "код зачёта")
    awards = {
        division.code: check_division(division, event.tournament_type, event.year.year)
        for division in report.divisions
    }

    # Блокируем параллельное создание одноимённых спортсменов даже в разных турнирах.
    with connection.cursor() as cursor:
        cursor.execute("LOCK TABLE athlete IN SHARE ROW EXCLUSIVE MODE")

    identities, questions = resolve_members(report.divisions)
    if questions:
        raise Conflict("ambiguous_names", "Уточните спортсменов и повторите полный запрос.", questions=questions)

    ratings = {}
    created_names = []
    games = 0
    for index, division in enumerate(report.divisions, 1):
        base = dict(tournament=event, div=division.code)
        Division.objects.create(**base, position=index, title=division.title, team_size=division.team_size)
        Member.objects.bulk_create([
            Member(**base, result_no=team.result_no, team_name=team.team_name)
            for team in division.teams_without_roster
        ])

        roster = {}
        seen = set()
        for person in division.members:
            athlete = identities[division.code, person.ref]
            if athlete.pk is None:
                athlete.save()
                created_names.append(athlete.name)
            elif person.grade and not (athlete.grade or "").strip():
                athlete.grade = person.grade
                athlete.save(update_fields=["grade"])
            if athlete.pk in seen:
                raise ValueError(f"{person.ref}: повтор спортсмена внутри зачёта.")

            seen.add(athlete.pk)
            roster[person.ref] = Member.objects.create(
                **base, sportsman=athlete, grade=person.grade, result_no=person.result_no,
                slot=person.slot, team_name=person.team_name,
            )

            if person.ref in awards[division.code]:
                if athlete.pk in ratings:
                    raise ValueError(f"{person.ref}: повторное начисление спортсмену за один турнир.")
                ratings[athlete.pk] = Rating(
                    tournament=event, year_id=event.year_id, sportsman=athlete,
                    points=awards[division.code][person.ref],
                )

        Stage.objects.bulk_create([
            Stage(**base, code=stage.code, title=stage.title, position=position)
            for position, stage in enumerate(division.stages, 1)
        ])

        for stage in division.stages:
            games += save_stage(base, stage, roster)

    Rating.objects.bulk_create(list(ratings.values()))
    article = save_news(event, report.news)
    result = {
        "tournament_id": event.pk, "dry_run": report.dry_run,
        "created_athletes": len(created_names), "created_athlete_names": created_names,
        "members": len(identities), "games": games, "news_id": None if report.dry_run else article.pk,
        "published": bool(article.published_at and article.published_at <= timezone.now()),
        "ratings": [{"name": row.sportsman.name, "points": row.points} for row in ratings.values()],
    }

    if report.dry_run:
        transaction.set_rollback(True)

    return result
