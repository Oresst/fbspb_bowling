from collections import defaultdict

from apps.tournaments.models import MatchKind, Outcome, Stage, TournamentType
from .individual import individual_context, individual_divisions


def playoff_panels(people, results, games, stages):
    """Собирает пары каждого раунда, посев и итоговые места из протокола."""
    matches = defaultdict(lambda: defaultdict(list))
    qualification = []
    standings = []
    next_labels = {
        "semi": "Выход в финал", "quarter": "Выход в полуфинал",
        "eighth": "Выход в 1/4 финала", "first": "Выход в 1/8 финала",
    }
    entry = {}
    order = {stage.code: stage.position for stage in stages}
    titles = {stage.code: stage.title for stage in stages}
    for result in sorted(results, key=lambda row: order[row.stage_code]):
        if result.match_kind:
            entry.setdefault(result.result_no, titles[result.stage_code])

    for result in results:
        number = result.result_no
        if number not in people:
            continue
        player = people[number]
        code = result.stage_code
        pins = games[code, number]
        total = result.official_total
        if total is None and pins:
            total = sum(pins)
        if result.final_place:
            standings.append({**player, "place": result.final_place})
        if result.match_kind:
            winner = result.outcome == Outcome.WON
            if result.match_kind in (MatchKind.GOLD, MatchKind.BRONZE):
                winner = result.final_place in (1, 3) or winner
            matches[code][result.match_kind, result.match_no].append({
                **player, "games": pins, "total": total, "winner": winner, "place": result.final_place,
            })
        elif code == "qual":
            average = result.official_average
            if average is None and pins:
                average = sum(pins) / len(pins)
            qualification.append({
                **player, "seed": result.stage_place, "games": pins, "total": total,
                "average": average, "entry": entry.get(number),
            })

    panels = []
    for stage in reversed(stages):
        cards = []
        for (kind, number), sides in matches[stage.code].items():
            if len(sides) != 2:
                continue
            left, right = sides
            if left["total"] is not None and right["total"] is not None and left["total"] != right["total"]:
                left["winner"] = left["total"] > right["total"]
                right["winner"] = not left["winner"]
            title = {MatchKind.GOLD: "За 1-е место", MatchKind.BRONZE: "За 3-е место"}.get(kind, f"Матч {number}")
            cards.append({"title": title, "sides": sides})
        if cards:
            panels.append({
                "key": stage.code, "title": stage.title, "matches": cards,
                "advance": next_labels.get(stage.code, "Выход в следующий раунд"),
            })
    if qualification:
        qualification.sort(key=lambda row: (row["seed"] is None, row["seed"]))
        entries = []
        for row in qualification:
            title = row["entry"]
            seed = row["seed"]
            if not title or not seed:
                continue
            if entries and entries[-1]["title"] == title and entries[-1]["last"] + 1 == seed:
                entries[-1]["last"] = seed
            else:
                entries.append({"title": title, "first": seed, "last": seed})
        panels.append({
            "key": "qual", "title": "Квалификация", "rows": qualification,
            "entries": entries,
        })
    if standings:
        standings.sort(key=lambda row: row["place"])
        panels.append({"key": "standings", "title": "Итоги", "rows": standings})
    return panels


def playoff_context(article):
    """Строит отдельные сетки личного Кубка и Финала А по порядку этапов."""
    groups = []
    stages = defaultdict(list)
    for stage in Stage.objects.filter(tournament=article.tournament).order_by("position"):
        stages[stage.div].append(stage)
    for division, people, results, games in individual_divisions(article.tournament):
        panels = playoff_panels(people, results, games, stages[division.div])
        if panels:
            groups.append({"code": division.div, "title": division.title, "panels": panels})
    if article.tournament.tournament_type == TournamentType.FINAL_A:
        return {"groups": groups, "stamp": "Результаты"}
    return individual_context(article, groups)
