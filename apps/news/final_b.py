from collections import defaultdict

from apps.athletes.models import Rating
from apps.athletes.statistics import profile_url
from apps.tournaments.models import Game, Member, Stage, StageResult


def final_b_context(article):
    """Собирает этапы выбывания в порядке протокола отдельно для каждого зачёта."""
    tournament = article.tournament
    stages = defaultdict(list)
    for stage in Stage.objects.filter(tournament=tournament).order_by("position"):
        stages[stage.div].append(stage)

    results = {
        (row.div, row.result_no, row.stage_code): row
        for row in StageResult.objects.filter(tournament=tournament)
    }
    games = defaultdict(list)
    for game in Game.objects.filter(tournament=tournament).order_by("block_no", "game_no"):
        games[game.member_id, game.stage_code].append(game.pins)
    points = dict(Rating.objects.filter(tournament=tournament).values_list("sportsman_id", "points"))
    members = defaultdict(list)
    for member in Member.objects.filter(tournament=tournament).select_related("sportsman"):
        members[member.div].append(member)

    groups = []
    for division in tournament.divisions.order_by("position"):
        code = division.div
        rounds = stages[code]
        if not rounds:
            continue
        players = []
        for member in members[code]:
            legs = []
            place = None
            for stage in rounds:
                result = results.get((code, member.result_no, stage.code))
                if not result:
                    legs.append(None)
                    continue
                place = result.final_place or place
                scores = games[member.pk, stage.code]
                total = result.official_total
                if total is None and scores:
                    total = sum(scores)
                legs.append({
                    "title": stage.title, "rank": result.stage_place, "scores": scores,
                    "total": total, "final": stage == rounds[-1],
                })
            if any(legs):
                players.append({
                    "name": member.sportsman.name, "place": place, "legs": legs,
                    "points": points.get(member.sportsman_id),
                    "profile": profile_url(member.sportsman_id, tournament.year.year),
                })
        if not players:
            continue
        players.sort(key=lambda player: (player["place"] is None, player["place"], player["name"]))
        groups.append({
            "code": code, "title": division.title, "players": players,
            "panels": stage_panels(rounds, players),
        })
    return {"groups": groups}


def stage_panels(rounds, players):
    """Определяет прошедших по участию в следующем этапе, сохраняя места из протокола."""
    panels = []
    for index, stage in enumerate(rounds):
        final = index == len(rounds) - 1
        rows = []
        for player in players:
            leg = player["legs"][index]
            if leg is None:
                continue
            rows.append({
                "player": player, "leg": leg, "rank": leg["rank"] or (player["place"] if final else None),
                "passed": not final and player["legs"][index + 1] is not None,
            })
        rows.sort(key=lambda row: (row["rank"] is None, row["rank"], row["player"]["name"]))
        difference = None
        if final and len(rows) == 2:
            first, second = (row["leg"]["total"] for row in rows)
            if first is not None and second is not None:
                difference = abs(first - second)
        panels.append({
            "key": "final" if final else f"round-{index + 1}", "title": stage.title,
            "final": final, "rows": rows, "passed": sum(row["passed"] for row in rows),
            "difference": difference,
        })
    return panels
