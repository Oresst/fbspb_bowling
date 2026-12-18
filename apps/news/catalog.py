import json
from datetime import date
from functools import lru_cache
from pathlib import Path

from django.templatetags.static import static
from django.urls import reverse
from django.utils import timezone

from .models import News


ARCHIVE_DETAILS = {"114"}
SOURCE = "https://xn--90aa5bhn.xn--p1ai"
LOCAL_COVERS = {"104": "champ.jpg", "106": "cup3.jpg"}


def published_news():
    """Скрывает черновики и отложенные публикации."""
    return News.objects.filter(published_at__lte=timezone.now()).order_by("-published_at", "-pk")


def normalize(text):
    return text.lower().replace("ё", "е")


@lru_cache(maxsize=1)
def archive():
    """Загружает карточки автономного макета без записи в базу."""
    path = Path(__file__).parent / "data" / "news.json"
    items = json.loads(path.read_text(encoding="utf-8"))
    for item in items:
        item["search"] = normalize(" ".join(item[key] for key in ("title", "text", "headline", "summary", "date")))
        item["date"] = date.fromisoformat(item["date"])
    return items


def archive_url(pk):
    """Переводит перенесённые публикации на локальные страницы."""
    if str(pk) in ARCHIVE_DETAILS:
        return reverse("core:archive_news", args=[pk])
    return f"{SOURCE}/news/{pk}/"


def archive_card(item):
    cover = ""
    if item["id"] in LOCAL_COVERS:
        cover = static("images/" + LOCAL_COVERS[item["id"]])
    elif item["pic"].startswith("/media/"):
        cover = SOURCE + item["pic"]
    return {
        "title": item["headline"], "summary": item["summary"], "date": item["date"],
        "category": "Результаты" if "результаты" in item["text"].lower() else "Новости",
        "views": item["views"], "cover": cover, "url": archive_url(item["id"]),
    }


def database_card(item):
    return {
        "title": item.title, "summary": item.short_description,
        "category": "Результаты" if item.tournament_id else "Новости",
        "date": timezone.localdate(item.published_at), "views": item.views_count,
        "cover": item.cover_key.url if item.cover_key else "",
        "url": reverse("core:news_detail", args=[item.pk]),
    }
