from collections import defaultdict

from apps.athletes.statistics import profile_url
from apps.tournaments.models import Game, MatchKind, Member, Outcome, StageResult


def qualification_row(person, result, pins, advanced):
    """Разбивает накопленные игры на блоки по шесть с общей нумерацией."""
    blocks = []
    for start in range(0, len(pins), 6):
        scores = pins[start:start + 6]
        blocks.append({
            "games": list(enumerate(scores, start + 1)),
            "total": sum(scores), "average": sum(scores) / len(scores),
        })
    total = result.official_total
    if total is None:
        total = sum(pins) if pins else None
    return {
        **person, "place": result.stage_place or result.final_place,
        "advanced": advanced, "blocks": blocks, "total": total,
        "average": sum(pins) / len(pins) if pins else None,
    }


def championship_panels(people, results, games):
    """Объединяет два отбора и группирует соперников по этапу и номеру матча."""
    matches = defaultdict(list)
    qualification = {"qual12": [], "qual18": []}
    semifinalists = {r.result_no for r in results if r.match_kind == MatchKind.REGULAR}
    third_block = {r.result_no for r in results if r.stage_code == "qual18"}

    for result in results:
        number = result.result_no
        person = people.get(number)
        if not person:
            continue
        code = result.stage_code
        pins = games[code, number]
        if result.match_kind:
            score = result.official_total
            if score is None and pins:
                score = sum(pins)
            matches[code, result.match_kind, result.match_no].append({
                **person, "score": score, "place": result.final_place,
                "winner": result.outcome == Outcome.WON or result.final_place in (1, 3),
            })
        elif code in qualification:
            advanced = number in (third_block if code == "qual12" else semifinalists)
            if code == "qual18":
                pins = games["qual12", number] + pins
            qualification[code].append(qualification_row(person, result, pins, advanced or bool(result.next_stage)))

    panels = []
    for key, title, kinds in (
        ("final", "Финалы", (MatchKind.GOLD, MatchKind.BRONZE)),
        ("semi", "Полуфиналы", (MatchKind.REGULAR,)),
    ):
        cards = []
        for kind in kinds:
            for (_, match_kind, number), sides in matches.items():
                if match_kind != kind or len(sides) != 2:
                    continue
                label = {
                    MatchKind.GOLD: "За 1-е место", MatchKind.BRONZE: "За 3-е место",
                    MatchKind.REGULAR: f"Полуфинал {number}",
                }[kind]
                cards.append({"title": label, "sides": sides})
        if cards:
            panels.append({"key": key, "title": title, "matches": cards})

    for key, title in (("qual18", "18 игр"), ("qual12", "12 игр")):
        rows = qualification[key]
        if rows:
            rows.sort(key=lambda row: (row["place"] is None, row["place"], row["name"]))
            panels.append({
                "key": key, "title": title, "rows": rows,
                "advanced": sum(row["advanced"] for row in rows),
            })
    return panels


def championship_context(article):
    """Загружает участников, партии и места отдельно для каждого зачёта."""
    tournament = article.tournament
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
    groups = []
    champion_scores = []
    for division in tournament.divisions.order_by("position"):
        code = division.div
        panels = championship_panels(people[code], results[code], games[code])
        if panels:
            for match in panels[0].get("matches", []):
                for side in match["sides"]:
                    if side["place"] == 1:
                        champion_scores.append(side["score"])
            groups.append({"code": code, "title": division.title, "panels": panels})
    headline = article.title.removesuffix(" — Личные соревнования")
    return {
        "groups": groups, "stamp": "Личные соревнования", "headline": headline,
        "heading": headline.replace("Санкт-Петербург", "Санкт‑Петербург"),
        "protocol_title": headline,
        "shared_score": champion_scores[0] if len(champion_scores) == 2 and len(set(champion_scores)) == 1 else None,
    }
