import json
from pathlib import Path

from django.core.serializers.json import DjangoJSONEncoder
from django.db.models import OuterRef, Subquery
from django.urls import reverse
from django.views.generic import TemplateView

from apps.news.catalog import archive_url, published_news

from .models import Tournament


RESULTS_DIR = Path(__file__).parent / "data" / "results"


class ResultsView(TemplateView):
    template_name = "tournaments/results.html"

    def get_results(self, year, tournaments):
        """Возвращает протоколы одного года из БД или соответствующего файла макета."""
        if year is None:
            return []
        if tournaments is not None:
            articles = published_news().filter(tournament_id=OuterRef("pk"))
            entries = (
                tournaments.filter(ends_on__year=year)
                .annotate(article_id=Subquery(articles.values("pk")[:1]))
                .order_by("-ends_on", "-id")
            )
            return [
                {
                    "number": number,
                    "name": event.name,
                    "ends_on": event.ends_on,
                    "file_url": event.pdf_key.url,
                    "news_url": reverse("core:news_detail", args=[event.article_id]) if event.article_id else None,
                }
                for number, event in enumerate(entries, start=1)
            ]
        path = RESULTS_DIR / f"{year}.json"
        entries = json.loads(path.read_text(encoding="utf-8"))
        for entry in entries:
            if entry["news_url"]:
                entry["news_url"] = archive_url(entry["news_url"].rstrip("/").split("/")[-1])
        return entries

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        tournaments = Tournament.objects.filter(pdf_key__isnull=False)
        database_years = {day.year for day in tournaments.dates("ends_on", "year")}
        archive_years = {int(path.stem) for path in RESULTS_DIR.glob("*.json") if path.stem.isdecimal()}
        seasons = sorted(database_years | archive_years, reverse=True)
        requested = self.request.GET.get("year")
        year = next((value for value in seasons if str(value) == requested), seasons[0] if seasons else None)
        context["year"] = year
        context["seasons"] = seasons
        context["results_data"] = json.dumps(
            self.get_results(year, tournaments if year in database_years else None),
            cls=DjangoJSONEncoder, ensure_ascii=False, separators=(",", ":"),
        )
        return context
