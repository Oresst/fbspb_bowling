import re
from collections import defaultdict

from django.http import Http404
from django.shortcuts import get_object_or_404

from apps.tournaments.models import PersonalResult, Stage, StageResult
from apps.tournaments.scoring import UNRATED

from .models import Athlete, Rating
from .statistics import individual_games


GRADES = {
    "МС": "Мастер спорта",
    "КМС": "Кандидат в мастера спорта",
    "1": "Первый разряд",
    "2": "Второй разряд",
    "3": "Третий разряд",
}


def select_year(years, requested):
    seasons = sorted(years, reverse=True)
    if not seasons:
        raise Http404
    year = next((value for value in seasons if str(value) == requested), seasons[0])
    return year, seasons


def database_profile(pk, requested):
    """Группирует партии по турнирам, сохраняя порядок этапов и игр."""
    athlete = get_object_or_404(Athlete, pk=pk)
    games = individual_games().filter(member__sportsman=athlete)
    ratings = Rating.objects.filter(sportsman=athlete).exclude(
        tournament__tournament_type__in=UNRATED,
    )
    years = set(athlete.memberships.values_list("tournament__year__year", flat=True))
    years.update(ratings.values_list("year__year", flat=True))
    year, seasons = select_year(years, requested)
    games = games.filter(tournament__year__year=year)
    stats = {"name": athlete.name, "grade": athlete.grade}
    if not games.exists():
        scores = ratings.filter(year__year=year, points__gt=0).order_by("-tournament__starts_on")
        results = [
            {"name": name, "short_name": short_name, "points": float(points)}
            for name, short_name, points in scores.values_list("tournament__name", "tournament__short_name", "points")
        ]
        return year, seasons, stats, results, True

    stages = Stage.objects.filter(tournament_id__in=games.values("tournament_id"))
    order = {stage.pk: stage.position for stage in stages}
    places = {}
    for result in PersonalResult.objects.filter(member__sportsman=athlete, tournament__year__year=year):
        key = (result.tournament_id, result.div, result.stage_code)
        if result.place:
            places[key] = result.place
    finals = StageResult.objects.filter(tournament_id__in=games.values("tournament_id"), final_place__isnull=False)
    final_places = {(r.tournament_id, r.div, r.result_no): r.final_place for r in finals}
    grouped = defaultdict(list)
    for game in games.select_related("tournament").order_by("-tournament__starts_on", "-tournament_id"):
        grouped[game.tournament].append(game)
    results = []
    for tournament, entries in grouped.items():
        entries.sort(key=lambda g: (order[g.tournament_id, g.div, g.stage_code], g.block_no, g.game_no))
        place = None
        for game in entries:
            place = places.get((tournament.pk, game.div, game.stage_code), place)
        last = entries[-1]
        place = final_places.get((tournament.pk, last.div, last.result_no), place)
        results.append({
            "name": tournament.name, "short_name": tournament.short_name,
            "place": place, "games": [g.pins for g in entries],
        })
    return year, seasons, stats, results, False


def summarize(games):
    """Учитывает все партии сыгранных турниров с одинаковым весом."""
    total = sum(games)
    return {
        "games": len(games), "total": total, "best": max(games), "worst": min(games),
        "average": round(total / len(games), 2),
    }


def short_label(name, index):
    match = re.search(r"(\d+)\s*этап", name, re.I)
    if match:
        return f"ПМ-{match[1]}"
    if name.startswith(("Кубок", "КСПБ")):
        return "КСПБ"
    if name.startswith(("Чемпионат", "ЧСПБ")):
        return "ЧСПБ"
    return name if len(name) <= 8 else str(index)


def get_profile(pk, requested):
    """Исключает нулевые турниры до расчёта сводки и построения графика."""
    year, seasons, source, rows, points_only = database_profile(pk, requested)
    stats = source.copy()
    results = []
    games = []
    for row in rows:
        if points_only:
            results.append(row)
        elif sum(row["games"]) > 0:
            games.extend(row["games"])
            results.append(dict(row, scores=row["games"], **summarize(row["games"])))
    if not points_only:
        stats = {"name": source["name"], "grade": source["grade"]}
        if games:
            stats.update(summarize(games))
    display = stats["name"].split()
    for index, row in enumerate(reversed(results), 1):
        row["label"] = row["short_name"] or short_label(row["name"], index)
    return {
        "year": year, "seasons": seasons, "stats": stats, "results": results,
        "points_only": points_only, "grade_title": GRADES.get(stats["grade"], ""),
        "display_name": " ".join(display), "initials": "".join(word[0] for word in display[:2]),
    }
