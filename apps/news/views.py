import json
from datetime import date
from pathlib import Path

from django.core.paginator import Paginator
from django.db.models import TextField, Value
from django.db.models.functions import Cast, Concat, Lower, Replace, TruncDate
from django.http import Http404
from django.templatetags.static import static
from django.views.generic import DetailView, TemplateView

from apps.tournaments.models import TournamentType
from .catalog import ARCHIVE_DETAILS, archive, archive_card, database_card, normalize, published_news
from .masters import database_matches, match_panels


TOURNAMENT_TEMPLATES = {
    TournamentType.MASTERS: "news/tournaments/masters.html",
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
        return published_news().select_related("tournament__year")

    def get_template_names(self):
        tournament = self.object.tournament
        if tournament and tournament.tournament_type in TOURNAMENT_TEMPLATES:
            return [TOURNAMENT_TEMPLATES[tournament.tournament_type]]
        return super().get_template_names()

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        article = self.object
        tournament = article.tournament
        if not tournament or tournament.tournament_type not in TOURNAMENT_TEMPLATES:
            return context

        context.update(
            tournament=tournament, lead=article.short_description,
            protocol=tournament.pdf_key.url if tournament.pdf_key else "",
            filename=tournament.pdf_filename,
            related=[database_card(item) for item in published_news().exclude(pk=article.pk)[:2]],
        )
        if tournament.tournament_type == TournamentType.MASTERS:
            matches = list(database_matches(tournament))
            context["panels"] = match_panels(matches, tournament.year.year)
        return context


class ArchiveNewsView(TemplateView):
    """Архивные номера не пересекаются с первичными ключами публикаций БД."""

    def get_context_data(self, **kwargs):
        pk = str(kwargs["pk"])
        if pk not in ARCHIVE_DETAILS:
            raise Http404
        path = Path(__file__).parent / "data" / f"{pk}.json"
        event = json.loads(path.read_text(encoding="utf-8"))
        self.template_name = TOURNAMENT_TEMPLATES[event["tournament_type"]]
        for key in ("starts_on", "ends_on"):
            event[key] = date.fromisoformat(event[key])
        items = {item["id"]: item for item in archive()}
        article = items[pk]
        context = super().get_context_data(**kwargs)
        context.update(
            article={"title": article["title"], "published_at": article["date"]},
            tournament=event, lead=event["lead"],
            protocol=static("protocols/" + event["protocol"]), filename=event["protocol"],
            related=[archive_card(items[number]) for number in event["related"]],
        )
        if event["tournament_type"] == TournamentType.MASTERS:
            context["panels"] = match_panels(event["matches"], event["year"], event["reports"], archived=True)
        return context
