import unicodedata

from apps.athletes.models import Athlete


# В старых протоколах Полина Кудрина выступала под фамилией Шутова.
PROTOCOL_NAMES = {"шутова полина": "Кудрина Полина"}


def normalized(name):
    """Убирает различия регистра, пробелов, ё и разложения букв при чтении PDF."""
    return " ".join(unicodedata.normalize("NFC", name).casefold().replace("ё", "е").split())


def distance(left, right):
    """Расстояние Левенштейна с отсечением после двух правок."""
    if abs(len(left) - len(right)) > 2:
        return 3
    previous = list(range(len(right) + 1))
    for index, char in enumerate(left, 1):
        row = [index]
        for column, other in enumerate(right, 1):
            row.append(min(row[-1] + 1, previous[column] + 1, previous[column - 1] + (char != other)))
        if min(row) > 2:
            return 3
        previous = row
    return previous[-1]


def resolve_members(divisions):
    """Не объединяет похожие имена без явного решения отправителя."""
    existing = Athlete.objects.in_bulk()
    candidates = [(normalized(a.name), a) for a in existing.values()]
    resolved = {}
    questions = []
    for division in divisions:
        for person in division.members:
            full_name = " ".join(unicodedata.normalize("NFC", person.name).split())
            if person.gender == Athlete.Gender.FEMALE:
                full_name = PROTOCOL_NAMES.get(normalized(full_name), full_name)
            name = normalized(full_name)
            if person.athlete_id:
                athlete = existing.get(person.athlete_id)
                if not athlete or athlete.gender != person.gender or distance(name, normalized(athlete.name)) > 2:
                    raise ValueError(f"{person.ref}: проверьте athlete_id, имя и пол.")
            else:
                exact = [a for key, a in candidates if key == name and a.gender == person.gender]
                if len(exact) == 1 and not person.confirm_new:
                    athlete = exact[0]
                else:
                    similar = []
                    if not person.confirm_new:
                        for key, candidate in candidates:
                            edits = distance(name, key)
                            if edits <= 2:
                                similar.append({
                                    "athlete_id": candidate.pk, "name": candidate.name,
                                    "gender": candidate.gender, "distance": edits,
                                })
                    if similar:
                        similar.sort(key=lambda item: item["distance"])
                        questions.append({
                            "division": division.code, "ref": person.ref, "name": person.name,
                            "question": f"Возможно, вы имели в виду этого спортсмена — {similar[0]['name']}?",
                            "candidates": similar,
                        })
                        continue
                    athlete = Athlete(name=full_name, gender=person.gender, grade=person.grade)
                    candidates.append((name, athlete))
            resolved[division.code, person.ref] = athlete
    return resolved, questions
