from collections import defaultdict

from apps.athletes.statistics import profile_url
from apps.tournaments.models import Game, Member, StageResult
from .round_robin import meridian_context, series


def pins_total_context(article):
    """Группирует партии по участникам, сохраняя порядок мест при равных суммах."""
    tournament = article.tournament
    results = {
        (row.div, row.result_no): row
        for row in StageResult.objects.filter(tournament=tournament, final_place__isnull=False)
    }
    games = defaultdict(list)
    for game in Game.objects.filter(tournament=tournament).order_by("block_no", "game_no"):
        games[game.member_id].append(game)

    players = defaultdict(list)
    for member in Member.objects.filter(tournament=tournament).select_related("sportsman"):
        result = results.get((member.div, member.result_no))
        if not result:
            continue
        scores = series(games[member.pk])
        if result.official_total is not None:
            scores["total"] = result.official_total
        elif not scores["games"]:
            scores["total"] = None
        players[member.div].append({
            **scores, "place": result.final_place,
            "name": member.sportsman.name, "grade": member.grade or member.sportsman.grade,
            "profile": profile_url(member.sportsman_id, tournament.year.year),
            "best": max((game.pins for game in scores["games"]), default=None),
        })

    groups = []
    for division in tournament.divisions.order_by("position"):
        rows = players[division.div]
        if not rows:
            continue
        rows.sort(key=lambda row: (row["place"], row["name"]))
        count = max(len(row["games"]) for row in rows)
        for row in rows:
            row["cells"] = row["games"] + [None] * (count - len(row["games"]))
        groups.append({
            "code": division.div, "title": division.title, "rows": rows,
            "numbers": range(1, count + 1), "columns": count + 4,
        })
    return meridian_context(article, groups)
