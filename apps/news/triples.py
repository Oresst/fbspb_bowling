from collections import defaultdict
from itertools import zip_longest

from apps.athletes.statistics import profile_url
from apps.tournaments.models import Game, MatchKind, Member, Outcome, StageResult


def team_result(result, members, games, year):
    """Собирает партии тройки по номерам игр, не заменяя пропуски нулями."""
    people = []
    for member in members:
        scores = games[member.pk, result.stage_code]
        total = sum(scores) if scores else None
        people.append({
            "name": member.sportsman.name,
            "surname": member.sportsman.name.partition(" ")[0],
            "grade": member.grade or member.sportsman.grade,
            "profile": profile_url(member.sportsman_id, year),
            "games": scores, "total": total, "average": total / len(scores) if scores else None,
        })
    totals = [
        sum(score for score in column if score is not None)
        for column in zip_longest(*(person["games"] for person in people))
    ]
    total = result.official_total
    if total is None and totals:
        total = sum(totals)
    average = result.official_average
    if average is None and not result.match_kind and totals:
        average = sum(totals) / sum(len(person["games"]) for person in people)
    return {
        "number": result.result_no, "seed": result.stage_place, "place": result.final_place,
        "people": people, "games": totals, "total": total, "average": average,
        "winner": result.outcome == Outcome.WON or result.final_place in (1, 3),
        "qualified": bool(result.next_stage),
    }


def division_panels(rows, members, games, year):
    """Связывает квалификацию с матчами по номеру команды внутри зачёта."""
    qualification = {}
    matches = defaultdict(list)
    for result in rows:
        roster = members[result.div, result.result_no]
        if not roster:
            continue
        team = team_result(result, roster, games, year)
        if result.match_kind:
            matches[result.match_kind, result.stage_code, result.match_no].append(team)
        else:
            qualification[result.result_no] = team

    finals = []
    semifinals = []
    for (kind, _, number), sides in matches.items():
        if len(sides) != 2:
            continue
        for team in sides:
            seed = qualification.get(team["number"])
            if seed:
                team["seed"] = seed["seed"]
                seed["qualified"] = True
        difference = None
        if all(team["total"] is not None for team in sides):
            difference = abs(sides[0]["total"] - sides[1]["total"])
        match = {"sides": sides, "difference": difference}
        if kind == MatchKind.REGULAR:
            semifinals.append(dict(match, title=f"Полуфинал {number}"))
        else:
            gold = kind == MatchKind.GOLD
            sides.sort(key=lambda team: team["place"] or 99)
            finals.append(dict(match, gold=gold, title="Матч за золото" if gold else "Матч за бронзу"))

    panels = []
    if finals:
        finals.sort(key=lambda match: not match["gold"])
        panels.append({"key": "final", "title": "Финалы", "matches": finals})
    if semifinals:
        panels.append({"key": "semi", "title": "Полуфиналы", "matches": semifinals})
    if qualification:
        teams = sorted(qualification.values(), key=lambda team: team["seed"] or team["number"])
        panels.append({"key": "qual", "title": "Квалификация", "teams": teams})
    return panels


def triples_context(article):
    """Загружает составы и результаты всех этапов без запросов для отдельных спортсменов."""
    tournament = article.tournament
    members = defaultdict(list)
    for member in Member.objects.filter(tournament=tournament).select_related("sportsman").order_by("slot"):
        members[member.div, member.result_no].append(member)
    games = defaultdict(list)
    for game in Game.objects.filter(tournament=tournament).order_by("block_no", "game_no"):
        games[game.member_id, game.stage_code].append(game.pins)
    rows = defaultdict(list)
    for row in StageResult.objects.filter(tournament=tournament).order_by("match_no", "side"):
        rows[row.div].append(row)
    groups = []
    for division in tournament.divisions.order_by("position"):
        panels = division_panels(rows[division.div], members, games, tournament.year.year)
        if panels:
            groups.append({"title": division.title, "code": division.div, "panels": panels})
    headline = article.title.removesuffix(" — Тройки")
    return {
        "groups": groups, "stamp": "Тройки", "headline": headline, "protocol_title": headline,
        "heading": headline.replace("Санкт-Петербург", "Санкт‑Петербург"),
    }
