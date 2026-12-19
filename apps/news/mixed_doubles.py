from collections import defaultdict
from datetime import date

from apps.athletes.models import Athlete
from apps.tournaments.models import PersonalResult, TournamentType
from .catalog import published_news
from .triples import division_panels, player_result, team_data


def personal_panels(tournament, members, games):
    """Собирает личные места квалификации, включая спортсменов без пары."""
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
    return panels


def mixed_doubles_context(article):
    """Строит сетку смешанных пар и отдельные таблицы личной квалификации."""
    tournament = article.tournament
    members, games, results = team_data(tournament)
    groups = []
    for code, rows in results.items():
        panels = division_panels(rows, members, games, tournament.year.year, preserve_sides=True)
        for panel in panels:
            if panel["key"] == "qual":
                panel["qualified"] = sum(team["qualified"] for team in panel["teams"])
        if panels:
            groups.append({"code": code, "title": "Пары", "panels": panels})

    personal = personal_panels(tournament, members, games)
    if personal:
        groups.append({
            "code": "personal", "title": "Личные результаты",
            "label": "Личная квалификация", "panels": personal,
        })
    headline = article.title.removesuffix(" — Смешанные пары")
    doubles = published_news().filter(
        tournament__year=tournament.year, tournament__tournament_type=TournamentType.DOUBLES,
    )
    return {
        "groups": groups, "headline": headline, "stamp": "Смешанные пары",
        "heading": headline.replace("Санкт-Петербург", "Санкт‑Петербург"),
        "protocol_title": "Смешанные пары", "doubles_news": doubles.first(),
        "separate_dates": (tournament.starts_on, tournament.ends_on) == (date(2026, 1, 26), date(2026, 1, 28)),
    }
