from collections import defaultdict

from apps.tournaments.models import MatchKind, Outcome
from .individual import individual_context, individual_divisions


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
    playoff = {r.result_no for r in results if r.match_kind}
    stepladder = any(r.stage_code == "quarter" for r in results)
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
                **person, "score": score, "place": result.final_place, "roll_off": result.roll_off,
                "winner": result.outcome == Outcome.WON or (code == "final" and result.final_place in (1, 3)),
            })
        elif code in qualification:
            advanced = number in (third_block if code == "qual12" else playoff)
            if code == "qual18":
                pins = games["qual12", number] + pins
            qualification[code].append(qualification_row(person, result, pins, advanced or bool(result.next_stage)))

    panels = []
    for key, title, kinds in (
        ("final", "Финалы", (MatchKind.GOLD, MatchKind.BRONZE)),
        ("semi", "Полуфинал" if stepladder else "Полуфиналы", (MatchKind.REGULAR,)),
        ("quarter", "Первый матч", (MatchKind.REGULAR,)),
    ):
        cards = []
        for kind in kinds:
            for (stage_code, match_kind, number), sides in matches.items():
                if stage_code != key or match_kind != kind or len(sides) != 2:
                    continue
                label = {
                    MatchKind.GOLD: "За 1-е место", MatchKind.BRONZE: "За 3-е место",
                    MatchKind.REGULAR: title if stepladder else f"Полуфинал {number}",
                }[kind]
                cards.append({"title": label, "sides": sides})
        if cards:
            panels.append({"key": key, "title": title, "matches": cards, "stepladder": stepladder})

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
    """Проверяет, совпали ли результаты победителей обоих финалов."""
    groups = []
    champion_scores = []
    for division, people, results, games in individual_divisions(article.tournament):
        code = division.div
        panels = championship_panels(people, results, games)
        if panels:
            for match in panels[0].get("matches", []):
                for side in match["sides"]:
                    if side["place"] == 1:
                        champion_scores.append(side["score"])
            groups.append({"code": code, "title": division.title, "panels": panels})
    context = individual_context(article, groups)
    if len(champion_scores) == 2 and len(set(champion_scores)) == 1:
        context["shared_score"] = champion_scores[0]
    return context
