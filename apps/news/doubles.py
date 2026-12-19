from datetime import date

from apps.tournaments.models import TournamentType
from .catalog import published_news
from .triples import add_personal_results, division_panels, team_data


def doubles_context(article):
    """Строит сетку каждого парного зачёта и таблицы личной квалификации."""
    tournament = article.tournament
    mixed = tournament.tournament_type == TournamentType.MIXED_DOUBLES
    members, games, results = team_data(tournament)
    groups = []
    genders = {code: team[0].sportsman.gender for (code, _), team in members.items() if team}
    titles = {"Мужчины": "Мужские пары", "Женщины": "Женские пары"}
    for division in tournament.divisions.order_by("position"):
        code = division.div
        panels = division_panels(results[code], members, games, tournament.year.year, preserve_sides=True)
        for panel in panels:
            if panel["key"] == "qual":
                panel["qualified"] = sum(team["qualified"] for team in panel["teams"])
        if panels:
            groups.append({
                "code": code, "panels": panels,
                "title": "Пары" if mixed else titles.get(division.title, division.title),
                "gender": None if mixed else genders.get(code),
            })

    add_personal_results(groups, tournament, members, games)
    labels = {
        TournamentType.DOUBLES: "Мужские и женские пары",
        TournamentType.MIXED_DOUBLES: "Смешанные пары",
    }
    stamp = labels[tournament.tournament_type]
    headline = article.title.removesuffix(f" — {stamp}").removesuffix(" — Пары")
    other_type = TournamentType.DOUBLES if mixed else TournamentType.MIXED_DOUBLES
    related = published_news().filter(tournament__year=tournament.year, tournament__tournament_type=other_type)
    return {
        "groups": groups, "headline": headline, "stamp": stamp,
        "heading": headline.replace("Санкт-Петербург", "Санкт‑Петербург"),
        "protocol_title": stamp, "doubles_news": related.first(), "other_pairs_title": labels[other_type],
        "separate_dates": mixed and (tournament.starts_on, tournament.ends_on) == (date(2026, 1, 26), date(2026, 1, 28)),
    }
