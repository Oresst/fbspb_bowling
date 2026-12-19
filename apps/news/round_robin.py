import re
from collections import defaultdict

from apps.athletes.statistics import profile_url
from apps.tournaments.models import Game, Member, Stage, StageResult


def series(games):
    """Считает статистику этапа по кеглям без бонусов."""
    pins = sum(game.pins for game in games)
    return {
        "games": games, "total": pins, "bonus": sum(game.bonus for game in games),
        "average": pins / len(games) if games else None,
    }


def round_robin_context(article):
    """Объединяет квалификацию и круговой финал по участнику внутри каждого зачёта."""
    tournament = article.tournament
    stages = defaultdict(list)
    for stage in Stage.objects.filter(tournament=tournament).order_by("position"):
        stages[stage.div].append(stage.code)

    results = {
        (row.div, row.stage_code, row.result_no): row
        for row in StageResult.objects.filter(tournament=tournament)
    }
    games = defaultdict(list)
    for game in Game.objects.filter(tournament=tournament).order_by("game_no"):
        games[game.member_id, game.stage_code].append(game)

    divisions = {}
    for division in tournament.divisions.order_by("position"):
        if stages[division.div]:
            divisions[division.div] = {"code": division.div, "title": division.title, "qual": [], "final": []}

    members = Member.objects.filter(tournament=tournament).select_related("sportsman")
    for member in members:
        codes = stages[member.div]
        if not codes:
            continue
        group = divisions[member.div]
        qualification = results.get((member.div, codes[0], member.result_no))
        qual = series(games[member.pk, codes[0]])
        if not qualification:
            continue
        person = {
            "name": member.sportsman.name, "grade": member.grade or member.sportsman.grade,
            "profile": profile_url(member.sportsman_id, tournament.year.year),
            "qual": qual, "place": qualification.stage_place or qualification.final_place,
            "total": qual["total"], "average": qual["average"],
        }
        group["qual"].append(person)
        if len(codes) < 2:
            continue
        result = results.get((member.div, codes[-1], member.result_no))
        if not result:
            continue
        final = series(games[member.pk, codes[-1]])
        count = len(qual["games"]) + len(final["games"])
        pins = qual["total"] + final["total"]
        total = result.official_total
        if total is None:
            total = result.carry_pins + final["total"] + final["bonus"]
        group["final"].append({
            **person, "place": result.final_place or result.stage_place,
            "carry": result.carry_pins, "final": final, "total": total,
            "average": pins / count if count else None,
        })

    groups = []
    for group in divisions.values():
        if not group["qual"]:
            continue
        for key in ("qual", "final"):
            group[key].sort(key=lambda row: (row["place"] or 100000, row["name"]))
        group["qual_count"] = max(len(row["qual"]["games"]) for row in group["qual"])
        group["final_count"] = max((len(row["final"]["games"]) for row in group["final"]), default=0)
        groups.append(group)

    return meridian_context(article, groups)


def meridian_context(article, groups):
    """Выносит номер этапа «Пулковского Меридиана» в подпись над заголовком."""
    context = {"groups": groups}
    title = re.fullmatch(r"(.+?)\s*[-–—·]\s*(\d+)(?:-й)?\s+(?:этап|тур)", article.title, re.I)
    if title:
        context.update(headline=title[1], stamp=f"{title[2]}-й этап")
    return context
