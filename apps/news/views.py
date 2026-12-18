import json
from datetime import date
from functools import lru_cache
from pathlib import Path

from django.core.paginator import Paginator
from django.db.models import TextField, Value
from django.db.models.functions import Cast, Concat, Lower, Replace, TruncDate
from django.templatetags.static import static
from django.urls import reverse
from django.utils import timezone
from django.views.generic import DetailView, TemplateView

from .models import News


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


def archive_card(item):
    cover = ""
    if item["id"] in LOCAL_COVERS:
        cover = static("images/" + LOCAL_COVERS[item["id"]])
    elif item["pic"].startswith("/media/"):
        cover = SOURCE + item["pic"]
    return {
        "title": item["headline"], "summary": item["summary"], "date": item["date"],
        "views": item["views"], "cover": cover, "url": f"{SOURCE}/news/{item['id']}/",
    }


def database_card(item):
    return {
        "title": item.title, "summary": item.short_description,
        "date": timezone.localdate(item.published_at), "views": item.views_count,
        "cover": item.cover_key.url if item.cover_key else "",
        "url": reverse("core:news_detail", args=[item.pk]),
    }


class NewsView(TemplateView):
    template_name = "news/list.html"

    def get_context_data(self, **kwargs):
        """Фильтрует ленту до пагинации и передаёт только текущие шесть карточек."""
        context = super().get_context_data(**kwargs)
        params = self.request.GET
        query = params.get("q", "").strip()
        words = normalize(query).split()
        items = published_news()
        years = [str(day.year) for day in items.dates("published_at", "year", order="DESC")]
        archived = not years
        if archived:
            items = archive()
            years = sorted({str(item["date"].year) for item in items}, reverse=True)
        year = params.get("year") if params.get("year") in years else ""

        if archived:
            items = [
                item for item in items
                if (not year or str(item["date"].year) == year)
                and all(word in item["search"] for word in words)
            ]
        else:
            if year:
                items = items.filter(published_at__year=year)
            if words:
                text = Concat(
                    "title", Value(" "), "short_description", Value(" "),
                    Cast(TruncDate("published_at"), TextField()), output_field=TextField(),
                )
                items = items.alias(
                    search=Replace(Lower(text), Value("ё"), Value("е"), output_field=TextField()),
                )
                for word in words:
                    items = items.filter(search__contains=word)

        paginator = Paginator(items, 6)
        try:
            number = max(1, int(params.get("page", "1")))
        except ValueError:
            number = 1
        page = paginator.get_page(number)
        card = archive_card if archived else database_card
        context.update(
            query=query, years=years, year=year, page=page,
            cards=[card(item) for item in page],
            highlight=page.number == 1 and not year and not query,
            pages=paginator.get_elided_page_range(page.number, on_each_side=1, on_ends=1),
        )
        return context


class NewsDetailView(DetailView):
    template_name = "news/detail.html"
    context_object_name = "article"

    def get_queryset(self):
        return published_news().select_related("tournament")
