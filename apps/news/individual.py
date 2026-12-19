from collections import defaultdict

from apps.athletes.statistics import profile_url
from apps.tournaments.models import Game, Member, StageResult


def individual_divisions(tournament):
    """Загружает участников, партии и места отдельно для каждого зачёта."""
    people = defaultdict(dict)
    results = defaultdict(list)
    games = defaultdict(lambda: defaultdict(list))
    for member in Member.objects.filter(tournament=tournament).select_related("sportsman"):
        grade = member.grade or member.sportsman.grade
        people[member.div][member.result_no] = {
            "name": member.sportsman.name,
            "grade": f"{grade} разряд" if grade in ("1", "2", "3") else grade,
            "profile": profile_url(member.sportsman_id, tournament.year.year),
        }
    for row in StageResult.objects.filter(tournament=tournament).order_by("match_no", "side"):
        results[row.div].append(row)
    for game in Game.objects.filter(tournament=tournament).order_by("block_no", "game_no"):
        games[game.div][game.stage_code, game.result_no].append(game.pins)
    for division in tournament.divisions.order_by("position"):
        code = division.div
        yield division, people[code], results[code], games[code]


def individual_context(article, groups):
    """Собирает заголовок и зачёты личного турнира."""
    headline = article.title.removesuffix(" — Личные соревнования")
    return {
        "groups": groups, "stamp": "Личные соревнования", "headline": headline,
        "heading": headline.replace("Санкт-Петербург", "Санкт‑Петербург"),
        "protocol_title": headline,
    }
