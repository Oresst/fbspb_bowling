import json
from datetime import date

from django.conf import settings
from django.core.exceptions import RequestDataTooBig
from django.db import transaction
from django.http import JsonResponse
from django.utils.crypto import constant_time_compare
from django.views.decorators.csrf import csrf_exempt

from apps.core.models import Year
from .models import Calendar


def parse_event(item, year):
    """Проверяет поля одного события до обращения к базе."""
    fields = {"name", "venue", "starts_on", "ends_on"}
    if not isinstance(item, dict) or item.keys() - fields:
        raise ValueError("Ожидается объект события без дополнительных полей.")
    for field in ("name", "venue", "starts_on", "ends_on"):
        value = item.get(field)
        if not isinstance(value, str) or not value.strip() or "\x00" in value:
            raise ValueError(f"{field} — обязательная непустая строка.")
        item[field] = value.strip()
        item[field].encode("utf-8")
    for field in ("starts_on", "ends_on"):
        try:
            day = date.fromisoformat(item[field])
        except ValueError:
            raise ValueError(f"{field} — ожидается дата ГГГГ-ММ-ДД.") from None
        if day.isoformat() != item[field] or day.year != year:
            raise ValueError(f"{field} — ожидается дата ГГГГ-ММ-ДД за выбранный год.")
        item[field] = day
    if item["starts_on"] > item["ends_on"]:
        raise ValueError("Дата окончания раньше даты начала.")
    return item


def event_key(name, starts_on):
    """Игнорирует регистр и повторные пробелы при поиске дубликатов."""
    return " ".join(name.casefold().split()), starts_on


@transaction.atomic
def save_events(year, events):
    """Сериализует загрузки одного года и сохраняет связи с регламентами."""
    season, _ = Year.objects.select_for_update().get_or_create(year=year)
    existing = {}
    for entry in Calendar.objects.select_for_update().filter(year=season):
        key = event_key(entry.name, entry.starts_on)
        if key in events and key in existing:
            raise ValueError("В календаре несколько совпадений. Устраните дубли в админке.")
        existing[key] = entry

    counts = {"created": 0, "updated": 0, "unchanged": 0}
    for key, data in events.items():
        entry = existing.get(key)
        if entry is None:
            Calendar.objects.create(year=season, **data)
            counts["created"] += 1
            continue
        changes = {
            field: data[field] for field in ("ends_on", "venue")
            if getattr(entry, field) != data[field]
        }
        if changes:
            Calendar.objects.filter(pk=entry.pk).update(**changes)
            counts["updated"] += 1
        else:
            counts["unchanged"] += 1
    return counts


@csrf_exempt
def import_calendar(request):
    """Принимает пакет событий только с отдельным токеном импорта."""
    if request.method != "POST":
        return JsonResponse({"error": "Требуется POST."}, status=405, headers={"Allow": "POST"})
    token = settings.CALENDAR_API_TOKEN
    if not token or not constant_time_compare(request.headers.get("Authorization", ""), f"Bearer {token}"):
        return JsonResponse({"error": "Требуется токен импорта."}, status=401,
                            headers={"WWW-Authenticate": "Bearer"})
    if request.content_type != "application/json":
        return JsonResponse({"error": "Требуется application/json."}, status=415)
    try:
        payload = json.loads(request.body.decode("utf-8"))
    except RequestDataTooBig:
        return JsonResponse({"error": "Слишком большой запрос."}, status=413)
    except (ValueError, RecursionError):
        return JsonResponse({"error": "Некорректный JSON."}, status=400)
    if not isinstance(payload, dict) or set(payload) != {"year", "events"}:
        return JsonResponse({"error": "Ожидаются поля year и events."}, status=400)
    year = payload["year"]
    if type(year) is not int or not 1000 <= year <= 9999:
        return JsonResponse({"error": "year — четырёхзначное целое число."}, status=400)
    items = payload["events"]
    if not isinstance(items, list) or not 1 <= len(items) <= 500:
        return JsonResponse({"error": "Ожидается от 1 до 500 событий."}, status=400)
    events = {}
    for index, item in enumerate(items):
        try:
            data = parse_event(item, year)
        except ValueError as exc:
            return JsonResponse({"index": index, "error": str(exc)}, status=400)
        key = event_key(data["name"], data["starts_on"])
        if key in events:
            return JsonResponse({"index": index, "error": "Повтор события в пакете."}, status=400)
        events[key] = data
    try:
        counts = save_events(year, events)
    except ValueError as exc:
        return JsonResponse({"error": str(exc)}, status=409)
    return JsonResponse({"year": year, **counts})
