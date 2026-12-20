from collections import defaultdict
from itertools import zip_longest

from apps.athletes.models import Athlete
from apps.athletes.statistics import profile_url
from apps.tournaments.models import Game, MatchKind, Member, Outcome, PersonalResult, StageResult


def player_result(member, scores, year):
    """Готовит личные партии для строки команды или индивидуального зачёта."""
    total = sum(scores) if scores else None
    return {
        "name": member.sportsman.name,
        "surname": member.sportsman.name.partition(" ")[0],
        "grade": member.grade or member.sportsman.grade,
        "profile": profile_url(member.sportsman_id, year),
        "games": scores, "total": total, "average": total / len(scores) if scores else None,
    }


def team_result(result, members, games, year):
    """Собирает партии команды по номерам игр, не заменяя пропуски нулями."""
    people = [player_result(member, games[member.pk, result.stage_code], year) for member in members]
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
        "team_name": members[0].team_name,
        "people": people, "games": totals, "total": total, "average": average,
        "winner": result.outcome == Outcome.WON or result.final_place in (1, 3),
        "qualified": bool(result.next_stage),
    }


def division_panels(rows, members, games, year, *, preserve_sides=False):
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
    first = []
    for (kind, code, number), sides in matches.items():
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
        if kind == MatchKind.REGULAR and code == "first":
            first.append(dict(match, title=f"Матч {number}"))
        elif kind == MatchKind.REGULAR:
            semifinals.append(dict(match, title=f"Полуфинал {number}"))
        else:
            gold = kind == MatchKind.GOLD
            if not preserve_sides:
                sides.sort(key=lambda team: team["place"] or 99)
            finals.append(dict(match, gold=gold, title="Матч за золото" if gold else "Матч за бронзу"))

    panels = []
    if finals:
        finals.sort(key=lambda match: not match["gold"])
        panels.append({"key": "final", "title": "Финалы", "matches": finals})
    if semifinals:
        panels.append({"key": "semi", "title": "Полуфиналы", "matches": semifinals})
    if first:
        panels.append({"key": "first", "title": "1/8 финала", "matches": first})
    if qualification:
        teams = sorted(qualification.values(), key=lambda team: team["seed"] or team["number"])
        panels.append({"key": "qual", "title": "Квалификация", "teams": teams})
    return panels


def team_data(tournament):
    """Загружает составы и результаты всех этапов без запросов для отдельных спортсменов."""
    members = defaultdict(list)
    for member in Member.objects.filter(tournament=tournament).select_related("sportsman").order_by("slot"):
        members[member.div, member.result_no].append(member)
    games = defaultdict(list)
    for game in Game.objects.filter(tournament=tournament).order_by("block_no", "game_no"):
        games[game.member_id, game.stage_code].append(game.pins)
    rows = defaultdict(list)
    for row in StageResult.objects.filter(tournament=tournament).order_by("match_no", "side"):
        rows[row.div].append(row)
    return members, games, rows


def add_personal_results(groups, tournament, members, games):
    """Собирает личные места квалификации, включая спортсменов без команды."""
    roster = {member.pk: member for team in members.values() for member in team}
    rows = defaultdict(list)
    results = PersonalResult.objects.filter(tournament=tournament, place__isnull=False).order_by("place", "member_id")
    for result in results:
        member = roster[result.member_id]
        scores = games[result.member_id, result.stage_code]
        player = player_result(member, scores, tournament.year.year)
        if result.official_total is not None:
            player["total"] = result.official_total
        rows[member.sportsman.gender].append({
            "number": member.pk, "seed": result.place, "people": [player],
            "total": player["total"], "average": player["average"], "games": scores,
            "unpaired": member.result_no is None,
        })

    panels = []
    for gender, title in ((Athlete.Gender.MALE, "Мужчины"), (Athlete.Gender.FEMALE, "Женщины")):
        if rows[gender]:
            panels.append({
                "key": gender, "title": title, "personal": True, "teams": rows[gender],
                "unpaired": sum(row["unpaired"] for row in rows[gender]),
            })
    if panels:
        groups.append({
            "code": "personal", "title": "Личные результаты",
            "label": "Личная квалификация", "panels": panels,
        })


def triples_context(article):
    """Разделяет результаты троек по зачётам."""
    tournament = article.tournament
    members, games, rows = team_data(tournament)
    groups = []
    genders = {code: team[0].sportsman.gender for (code, _), team in members.items() if team}
    stamp = "Тройки"
    titles = {"Мужчины": "Мужские тройки", "Женщины": "Женские тройки"}
    for division in tournament.divisions.order_by("position"):
        panels = division_panels(rows[division.div], members, games, tournament.year.year)
        for panel in panels:
            if panel["key"] == "qual":
                panel["qualified"] = sum(team["qualified"] for team in panel["teams"])
        if panels:
            if division.div == "mixed":
                stamp = "Смешанные тройки"
            groups.append({
                "title": titles.get(division.title, division.title), "code": division.div,
                "gender": None if division.div == "mixed" else genders.get(division.div),
                "panels": panels,
            })
    add_personal_results(groups, tournament, members, games)
    headline = article.title.removesuffix(f" — {stamp}")
    return {
        "groups": groups, "stamp": stamp, "headline": headline, "protocol_title": headline,
        "heading": headline.replace("Санкт-Петербург", "Санкт‑Петербург"),
    }
