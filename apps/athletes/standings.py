import json
from functools import lru_cache
from operator import itemgetter
from pathlib import Path

from apps.tournaments.models import TournamentType
from .models import Athlete, Rating
from .statistics import archive_rows, profile_url


@lru_cache(maxsize=1)
def archived_seasons():
    """Читает данные исходного макета для сезонов без начислений в БД."""
    path = Path(__file__).parent / "data" / "ratings.json"
    return json.loads(path.read_text(encoding="utf-8"))


def database_season(entries):
    """Собирает общую сетку турниров и очки обеих категорий за один год."""
    events = {}
    athletes = {}
    finals = set()
    for event_id, event_name, event_type, athlete_id, name, gender, points in entries:
        events[event_id] = event_name
        if event_type in (TournamentType.FINAL_A, TournamentType.FINAL_B):
            finals.add(event_id)
        athlete = athletes.setdefault(athlete_id, {"name": name, "gender": gender, "points": {}})
        athlete["points"][event_id] = points

    season = {gender: [] for gender in Athlete.Gender.values}
    season["events"] = list(events.values())
    for athlete_id, athlete in athletes.items():
        season[athlete["gender"]].append({
            "name": athlete["name"],
            "athlete_id": athlete_id,
            "scores": [athlete["points"].get(key, 0) for key in events],
        })
    final_indices = {index for index, key in enumerate(events) if key in finals}
    return season, final_indices


def calculate_row(name, scores, profile_url=None, *, final_indices=()):
    """При равных очках первыми вычитаются более ранние турниры."""
    eligible = (index for index in range(len(scores)) if index not in final_indices)
    excluded = sorted(eligible, key=scores.__getitem__)[:2]
    total = sum(scores)
    return {
        "name": name,
        "profile_url": profile_url,
        "total": total,
        "adjusted": total - sum(scores[index] for index in excluded),
        "scores": [(points, index in excluded) for index, points in enumerate(scores)],
    }


def season_standings(data, final_indices, *, from_archive):
    """Сохраняет порядок по сумме и место с вычетом для каждой категории."""
    season = {"events": data["events"], "from_archive": from_archive}
    for gender in Athlete.Gender.values:
        rows = [calculate_row(**athlete, final_indices=final_indices) for athlete in data[gender]]
        rows.sort(key=itemgetter("total"), reverse=True)
        # При равном рейтинге с вычетом сохраняем порядок по общей сумме.
        by_rating = sorted(rows, key=itemgetter("adjusted"), reverse=True)
        for rank, row in enumerate(by_rating, start=1):
            row["rating_rank"] = rank
        season[gender] = rows
    return season


def get_standings(requested_year):
    """Для списка сезонов выбирает только годы, а очки загружает за один сезон."""
    ratings = Rating.objects.exclude(tournament__tournament_type=TournamentType.NON_RATED)
    database_years = set(ratings.values_list("year__year", flat=True).distinct())
    archive = archived_seasons()
    seasons = sorted(database_years.union(map(int, archive)), reverse=True)
    year = next((value for value in seasons if str(value) == requested_year), seasons[0])

    if year in database_years:
        entries = (
            ratings.filter(year__year=year)
            .order_by("tournament__starts_on", "tournament_id", "sportsman_id")
            .values_list(
                "tournament_id", "tournament__name", "tournament__tournament_type",
                "sportsman_id", "sportsman__name", "sportsman__gender", "points",
            )
        )
        data, finals = database_season(entries)
    else:
        data = archive[str(year)]
        # В макете есть только заголовки столбцов без кодов турниров.
        finals = {i for i, title in enumerate(data["events"]) if title in ("Финал А", "Финал Б")}

    archived = year not in database_years
    linked = {"events": data["events"]}
    for gender in Athlete.Gender.values:
        linked[gender] = []
        if archived:
            ids = {row["name"]: row["athlete_id"] for row in archive_rows(year)[gender]}
        for athlete in data[gender]:
            athlete_id = ids.get(athlete["name"]) if archived else athlete["athlete_id"]
            url = profile_url(athlete_id, year, archived) if athlete_id else None
            linked[gender].append(dict(name=athlete["name"], scores=athlete["scores"], profile_url=url))
    standings = season_standings(linked, finals, from_archive=archived)
    return year, seasons, standings
