from collections import defaultdict

from apps.athletes.statistics import profile_url
from apps.tournaments.models import Game, MatchKind, Member, Outcome, StageResult


ROUNDS = {
    MatchKind.GOLD: ("Финалы", "Финал"),
    MatchKind.BRONZE: ("За 3-е место", "За 3-е место"),
}


def database_matches(tournament):
    """Собирает стороны медальных матчей по зачёту, этапу и номеру матча."""
    members = {
        (member.div, member.result_no): member
        for member in Member.objects.filter(tournament=tournament, result_no__isnull=False)
        .select_related("sportsman")
    }
    games = defaultdict(dict)
    for game in Game.objects.filter(tournament=tournament):
        games[game.member_id, game.stage_code][game.game_no] = game.pins

    matches = defaultdict(list)
    results = StageResult.objects.filter(tournament=tournament, match_kind__in=ROUNDS)
    for result in results.order_by("match_no", "side"):
        member = members.get((result.div, result.result_no))
        if not member:
            continue
        scores = games[member.pk, result.stage_code]
        key = (result.div, result.stage_code, result.match_no, result.match_kind)
        matches[key].append({
            "athlete_id": member.sportsman_id,
            "name": member.sportsman.name,
            "games": [scores.get(number) for number in range(1, max(scores, default=0) + 1)],
            "score": result.series_score,
            "roll_off": result.roll_off,
            "winner": result.outcome == Outcome.WON or result.final_place in (1, 3),
        })

    divisions = {division.div: division for division in tournament.divisions.all()}
    for key in sorted(matches, key=lambda key: divisions[key[0]].position):
        div, _, _, kind = key
        rows = matches[key]
        if len(rows) == 2:
            yield {"kind": kind, "title": divisions[div].title, "rows": rows}


def match_panels(matches, year, reports=None, archived=False):
    """Сохраняет нулевые партии и отмечает победителей партий и серий отдельно."""
    panels = []
    for kind, (label, title) in ROUNDS.items():
        tables = []
        for match in matches:
            if match["kind"] != kind:
                continue
            rows = sorted((row.copy() for row in match["rows"]), key=lambda row: not row["winner"])
            count = max(3, *(len(row["games"]) for row in rows))
            for row in rows:
                row["games"] = row["games"] + [None] * (count - len(row["games"]))
                if any(pins is not None and pins > 0 for pins in row["games"]):
                    row["profile"] = profile_url(row["athlete_id"], year, archived)
                if row["score"] is not None:
                    row["score"] = format(row["score"], ".2f").rstrip("0").rstrip(".").replace(".", ",")
            for row, opponent in zip(rows, reversed(rows)):
                row["cells"] = [
                    {"pins": pins, "won": pins is not None and other is not None and pins > other}
                    for pins, other in zip(row["games"], opponent["games"])
                ]
            tables.append({
                "division": match["title"], "rows": rows, "games": range(1, count + 1),
                "roll_off": any(row.get("roll_off") for row in rows),
            })
        if tables:
            panels.append({
                "kind": kind, "label": label, "title": title, "tables": tables,
                "report": (reports or {}).get(kind, ""),
            })
    return panels
