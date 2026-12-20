"""Очки основного городского рейтинга за один турнир."""
from .models import TournamentType as Type


PERSONAL = {Type.DOUBLES, Type.MIXED_DOUBLES, Type.TRIPLES, Type.FIVES}
UNRATED = {Type.VETERANS, Type.MASTERS, Type.NON_RATED, Type.MIXED_FOURS, Type.BAKER_FIVES}
FINAL_POINTS = {
    "male": (6, 5, 4, 3, 3, 3, 3, 3, 2),
    "female": (4, 3, 2),
}


def rating_points(kind, gender, place, *, year=None):
    """Шкалу финалов задают итоговые таблицы ПМ, остальные очки убывают до единицы."""
    if kind in UNRATED:
        return None

    if kind in (Type.FINAL_A, Type.FINAL_B):
        scale = FINAL_POINTS[gender]
        return scale[place - 1] if place <= len(scale) else 1

    if kind in (Type.SPB_CUP, Type.SPB_CHAMPIONSHIP):
        male_first = 35 if year in (2022, 2023, 2024) else 25
        first = male_first if gender == "male" else 15
    elif year in (2022, 2023, 2024) and (kind in (Type.PINS_TOTAL, Type.ROUND_ROBIN) or kind in PERSONAL):
        first = 25 if gender == "male" else 10
    else:
        first = 20 if gender == "male" else 10

    return max(1, first + 1 - place)
