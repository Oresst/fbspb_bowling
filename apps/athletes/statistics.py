import json
from pathlib import Path

from django.db.models import Avg, Count, Exists, F, Max, Min, OuterRef, Sum
from django.urls import reverse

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
        row["athlete_id"] = row.pop("member__sportsman_id")
        row["place"] = len(category) + 1
        category.append(row)
    return statistics


def profile_url(athlete_id, year):
    return reverse("core:athlete_profile", args=[athlete_id], query={"year": year})


def individual_games():
    """Отбирает личные партии рейтинговых турниров для статистики и профиля."""
    # Отбрасываем только турниры, в которых у спортсмена сумма кеглей равна нулю.
    positive_games = Game.objects.filter(
        tournament_id=OuterRef("tournament_id"),
        member__sportsman_id=OuterRef("member__sportsman_id"),
        pins__gt=0,
    )
    return Game.objects.filter(Exists(positive_games)).exclude(tournament__tournament_type__in=[
        TournamentType.NON_RATED, TournamentType.MIXED_FOURS, TournamentType.BAKER_FIVES,
    ])


def get_statistics(requested_year):
    """Использует архив макета только для сезонов без личных партий в БД."""
    games = individual_games()
    years = set(games.order_by().values_list("tournament__year__year", flat=True).distinct())
    archives = {int(path.stem): path for path in ARCHIVE.glob("*.json")}
    seasons = sorted(years.union(archives, {2026}), reverse=True)
    year = next((value for value in seasons if str(value) == requested_year), seasons[0])
    if year in archives and year not in years:
        return year, seasons, json.loads(archives[year].read_text(encoding="utf-8"))
    data = aggregate_games(games.filter(tournament__year__year=year))
    for rows in data.values():
        for row in rows:
            row["profile_url"] = profile_url(row["athlete_id"], year)
    return year, seasons, data
