from collections import defaultdict

from apps.athletes.statistics import profile_url
from apps.tournaments.models import MatchKind, Member, Outcome, StageResult, TeamRound


def qualification_row(team, result, rounds):
    """Учитывает обе партии и только те очки, которые указаны в протоколе."""
    total = sum(row.pins_1 + row.pins_2 for row in rounds)
    average = total / (2 * len(rounds)) if rounds else None
    points = sum(row.points for row in rounds if row.points is not None)
    return {
        **team, "place": result.stage_place, "rounds": rounds,
        "total": result.official_total if result.official_total is not None else total,
        "average": result.official_average if result.official_average is not None else average,
        "points": result.award_points if result.award_points is not None else points,
    }


def match_card(pair):
    """Сравнивает партии отдельно от исхода матча и суммы дополнительных бросков."""
    sides = []
    kind = pair[0][0].match_kind
    title = {
        MatchKind.GOLD: "За 1-е место",
        MatchKind.BRONZE: "За 3-е место",
        MatchKind.REGULAR: f"Полуфинал {pair[0][0].match_no}",
    }[kind]
    for (result, team, pins), (_, _, opponent) in zip(pair, reversed(pair)):
        throws = (result.roll_off or "").split()
        sides.append({
            **team, "place": result.final_place, "score": result.series_score,
            "won": result.outcome == Outcome.WON or result.final_place in (1, 3),
            "throws": throws, "roll_total": sum(10 if item == "X" else int(item) for item in throws),
            "games": [
                {"pins": value, "better": i < len(opponent) and value > opponent[i]}
                for i, value in enumerate(pins)
            ],
        })
    return {"title": title, "sides": sides, "roll_off": any(side["throws"] for side in sides)}


def mixed_fours_context(article):
    """Собирает составы, квалификацию и пары плей-офф из командного протокола."""
    tournament = article.tournament
    teams = {}
    members = Member.objects.filter(tournament=tournament).select_related("sportsman").order_by("slot")
    for member in members:
        team = teams.setdefault((member.div, member.result_no), {
            "name": member.team_name or f"Команда №{member.result_no}", "people": [],
        })
        if member.sportsman_id is None:
            continue
        team["people"].append({
            "name": member.sportsman.name, "surname": member.sportsman.name.partition(" ")[0],
            "profile": profile_url(member.sportsman_id, tournament.year.year),
        })

    games = defaultdict(list)
    for row in TeamRound.objects.filter(tournament=tournament).order_by("round_no"):
        games[row.div, row.stage_code, row.result_no].append(row)

    qualification = []
    matches = defaultdict(list)
    results = StageResult.objects.filter(tournament=tournament).order_by("match_no", "side", "stage_place")
    for result in results:
        team = teams.get((result.div, result.result_no))
        if not team:
            continue
        rounds = games[result.div, result.stage_code, result.result_no]
        if not result.match_kind:
            qualification.append(qualification_row(team, result, rounds))
            continue
        pins = [value for row in rounds for value in (row.pins_1, row.pins_2)]
        key = (result.match_kind, result.div, result.stage_code, result.match_no)
        matches[key].append((result, team, pins))

    panels = []
    for code, title, kinds in (
        ("final", "Финалы", (MatchKind.GOLD, MatchKind.BRONZE)),
        ("semi", "Полуфиналы", (MatchKind.REGULAR,)),
    ):
        cards = [
            match_card(pair) for kind in kinds for key, pair in matches.items()
            if key[0] == kind and len(pair) == 2
        ]
        if cards:
            panels.append({
                "code": code, "title": title, "cards": cards,
                "roll_off": any(card["roll_off"] for card in cards),
            })
    if qualification:
        panels.append({"code": "qual", "title": "Квалификация", "teams": qualification})

    stamp = tournament.get_tournament_type_display()
    headline = article.title.removesuffix(f" — {stamp}")
    return {
        "panels": panels, "headline": headline, "stamp": stamp, "protocol_title": stamp,
        "has_rosters": any(team["people"] for team in teams.values()),
    }
