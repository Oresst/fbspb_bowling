from operator import itemgetter

from apps.tournaments.models import TournamentType
from apps.tournaments.scoring import UNRATED
from .models import Athlete, Rating
from .statistics import profile_url


def database_season(entries, year):
    """Собирает общую сетку турниров и очки обеих категорий за один год."""
    events = {}
    athletes = {}
    finals = set()
    for event_id, event_name, short_name, event_type, athlete_id, name, gender, grade, points in entries:
        events[event_id] = {"name": event_name, "label": short_name or event_name}
        if event_type in (TournamentType.FINAL_A, TournamentType.FINAL_B):
            finals.add(event_id)
        athlete = athletes.setdefault(athlete_id, {"name": name, "gender": gender, "grade": grade, "points": {}})
        athlete["points"][event_id] = points

    season = {gender: [] for gender in Athlete.Gender.values}
    season["events"] = list(events.values())
    for athlete_id, athlete in athletes.items():
        season[athlete["gender"]].append({
            "name": athlete["name"],
            "profile_url": profile_url(athlete_id, year),
            "grade": athlete["grade"],
            "scores": [athlete["points"].get(key, 0) for key in events],
        })
    final_indices = {index for index, key in enumerate(events) if key in finals}
    return season, final_indices


def has_deductions(events):
    """Вычеты действуют с третьего рейтингового турнира сезона."""
    return len(events) >= 3


def calculate_row(name, scores, profile_url=None, *, grade=None, final_indices=()):
    """При равных очках первыми вычитаются более ранние турниры."""
    eligible = (index for index in range(len(scores)) if index not in final_indices)
    excluded = sorted(eligible, key=scores.__getitem__)[:2] if has_deductions(scores) else []
    total = sum(scores)
    return {
        "name": name,
        "profile_url": profile_url,
        "grade": grade,
        "total": total,
        "adjusted": total - sum(scores[index] for index in excluded),
        "scores": [(points, index in excluded) for index, points in enumerate(scores)],
    }


def season_standings(data, final_indices):
    """Сохраняет порядок по сумме и место с вычетом для каждой категории."""
    season = {"events": data["events"]}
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
    ratings = Rating.objects.exclude(tournament__tournament_type__in=UNRATED)
    seasons = list(ratings.order_by("-year__year").values_list("year__year", flat=True).distinct())
    latest = seasons[0] if seasons else None
    year = next((value for value in seasons if str(value) == requested_year), latest)
    entries = ratings.none()
    if year is not None:
        entries = (
            ratings.filter(year__year=year)
            .order_by("tournament__starts_on", "tournament_id", "sportsman_id")
            .values_list(
                "tournament_id", "tournament__name", "tournament__short_name", "tournament__tournament_type",
                "sportsman_id", "sportsman__name", "sportsman__gender", "sportsman__grade", "points",
            )
        )
    data, finals = database_season(entries, year)
    return year, seasons, season_standings(data, finals)
