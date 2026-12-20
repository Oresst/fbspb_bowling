from apps.athletes.models import Athlete
from apps.tournaments.models import TeamRound

from .triples import add_personal_results, division_panels, team_data


def add_series(match, rounds, code, stage):
    """Сопоставляет командные партии соперников и отмечает победу в каждой игре."""
    left, right = match["sides"]
    for team in (left, right):
        team["series"] = []
        team["wins"] = 0
    left_games = rounds.get((code, stage, left["number"]), ())
    right_games = rounds.get((code, stage, right["number"]), ())
    for a, b in zip(left_games, right_games):
        if a is None or b is None:
            continue
        for team, score, opponent in ((left, a, b), (right, b, a)):
            team["series"].append({"pins": score, "won": score > opponent})
            if score > opponent:
                team["wins"] += 1


def fives_context(article):
    """Объединяет личную квалификацию пятёрок и командные матчи плей-офф."""
    tournament = article.tournament
    members, games, rows = team_data(tournament)
    rounds = {
        (row.div, row.stage_code, row.result_no): (row.pins_1, row.pins_2, row.pins_3)
        for row in TeamRound.objects.filter(tournament=tournament)
    }
    groups = []
    for division in tournament.divisions.order_by("position"):
        code = division.div
        panels = division_panels(rows[code], members, games, tournament.year.year)
        if not panels:
            continue
        for panel in panels:
            if panel["key"] == "qual":
                panel["qualified"] = sum(team["qualified"] for team in panel["teams"])
            for match in panel.get("matches", []):
                add_series(match, rounds, code, panel["key"])
        groups.append({
            "code": code, "title": division.title, "panels": panels,
            "gender": {"men": Athlete.Gender.MALE, "women": Athlete.Gender.FEMALE}.get(code),
        })
    add_personal_results(groups, tournament, members, games)
    headline = article.title.removesuffix(" — Пятёрки")
    return {
        "groups": groups, "stamp": "Пятёрки", "headline": headline,
        "heading": headline.replace("Санкт-Петербург", "Санкт‑Петербург"),
        "protocol_title": article.title,
    }
