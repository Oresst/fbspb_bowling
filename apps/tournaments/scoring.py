"""Очки основного городского рейтинга за один турнир."""
from .models import TournamentType as Type


PERSONAL = {Type.DOUBLES, Type.MIXED_DOUBLES, Type.TRIPLES}
UNRATED = {Type.VETERANS, Type.MASTERS, Type.NON_RATED, Type.MIXED_FOURS, Type.BAKER_FIVES}
FINAL_POINTS = {
    "male": (6, 5, 4, 3, 3, 3, 3, 3, 2),
    "female": (4, 3, 2),
}


def rating_points(kind, gender, place):
    """Шкалу финалов задают итоговые таблицы ПМ, остальные очки убывают до единицы."""
    if kind in UNRATED:
        return None
    if kind in (Type.FINAL_A, Type.FINAL_B):
        scale = FINAL_POINTS[gender]
        return scale[place - 1] if place <= len(scale) else 1
    first = 20 if gender == "male" else 10
    if kind in (Type.SPB_CUP, Type.SPB_CHAMPIONSHIP):
        first += 5
    return max(1, first + 1 - place)
