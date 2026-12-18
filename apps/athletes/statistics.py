import json
from pathlib import Path

from django.db.models import Avg, Count, F, Max, Min, Sum

from apps.tournaments.models import Game, TournamentType
from .models import Athlete


ARCHIVE = Path(__file__).parent / "data" / "statistics"


def aggregate_games(games):
    """Считает личные партии всех этапов без бонусов и переноса очков."""
    rows = games.values(
        "member__sportsman_id",
        name=F("member__sportsman__name"),
        gender=F("member__sportsman__gender"),
        grade=F("member__sportsman__grade"),
    ).annotate(
        games=Count("pins"),
        worst=Min("pins"),
        best=Max("pins"),
        total=Sum("pins"),
        average=Avg("pins"),
    ).order_by("-average", "name", "member__sportsman_id")

    statistics = {gender: [] for gender in Athlete.Gender.values}
    for row in rows:
        category = statistics[row.pop("gender")]
        del row["member__sportsman_id"]
        row["place"] = len(category) + 1
        category.append(row)
    return statistics


def get_statistics(requested_year):
    """Использует архив макета только для сезонов без личных партий в БД."""
    games = Game.objects.exclude(tournament__tournament_type__in=[
        TournamentType.NON_RATED, TournamentType.MIXED_FOURS, TournamentType.BAKER_FIVES,
    ])
    years = set(games.order_by().values_list("tournament__year__year", flat=True).distinct())
    archives = {int(path.stem): path for path in ARCHIVE.glob("*.json")}
    seasons = sorted(years.union(archives), reverse=True)
    year = next((value for value in seasons if str(value) == requested_year), seasons[0])
    if year in years:
        data = aggregate_games(games.filter(tournament__year__year=year))
    else:
        data = json.loads(archives[year].read_text(encoding="utf-8"))
    return year, seasons, data
