from datetime import date

from apps.tournaments.models import TournamentType
from .catalog import published_news
from .triples import add_personal_results, division_panels, team_data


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

    add_personal_results(groups, tournament, members, games)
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
