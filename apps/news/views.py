from django.core.paginator import Paginator
from django.db.models import F, TextField, Value
from django.db.models.functions import Cast, Concat, Lower, Replace, TruncDate
from django.views.generic import DetailView, TemplateView

from apps.tournaments.models import TournamentType
from .catalog import archive, archive_card, database_card, normalize, published_news
from .doubles import doubles_context
from .final_b import final_b_context
from .fives import fives_context
from .information import information_blocks
from .masters import database_matches, match_panels
from .mixed_fours import mixed_fours_context
from .models import News
from .pins_total import pins_total_context
from .round_robin import round_robin_context
from .spb_championship import championship_context
from .spb_cup import playoff_context
from .triples import triples_context


TOURNAMENT_TEMPLATES = {
    TournamentType.FINAL_A: "news/tournaments/final_a.html",
    TournamentType.VETERANS: "news/tournaments/spb_cup.html",
    TournamentType.SPB_CUP: "news/tournaments/spb_cup.html",
    TournamentType.SPB_CHAMPIONSHIP: "news/tournaments/spb_championship.html",
    TournamentType.FIVES: "news/tournaments/fives.html",
    TournamentType.TRIPLES: "news/tournaments/triples.html",
    TournamentType.DOUBLES: "news/tournaments/doubles.html",
    TournamentType.MIXED_DOUBLES: "news/tournaments/mixed_doubles.html",
    TournamentType.MIXED_FOURS: "news/tournaments/mixed_fours.html",
    TournamentType.PINS_TOTAL: "news/tournaments/pins_total.html",
    TournamentType.FINAL_B: "news/tournaments/final_b.html",
    TournamentType.ROUND_ROBIN: "news/tournaments/round_robin.html",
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

    def render_to_response(self, context, **response_kwargs):
        response = super().render_to_response(context, **response_kwargs)
        if self.request.method == "GET":
            response.add_post_render_callback(self.count_view)
        return response

    def count_view(self, response):
        """Засчитываем открытие после успешного рендеринга страницы новости."""
        if response.status_code == 200:
            News.objects.filter(pk=self.object.pk).update(views_count=F("views_count") + 1)

    def get_template_names(self):
        tournament = self.object.tournament
        if tournament is None:
            return ["news/information.html"]
        if tournament.tournament_type in TOURNAMENT_TEMPLATES:
            return [TOURNAMENT_TEMPLATES[tournament.tournament_type]]
        return super().get_template_names()

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        article = self.object
        tournament = article.tournament
        context["related"] = [database_card(item) for item in published_news().exclude(pk=article.pk)[:2]]
        if tournament is None:
            lead = article.short_description.strip()
            body = article.description.strip()
            context.update(
                stamp="Новости федерации", lead=lead if lead != article.title.strip() else "",
                blocks=information_blocks(body) if body != lead else [],
            )
            return context
        if tournament.tournament_type not in TOURNAMENT_TEMPLATES:
            return context

        context.update(
            tournament=tournament, lead=article.short_description,
            protocol=tournament.pdf_key.url if tournament.pdf_key else "",
            filename=tournament.pdf_filename,
        )
        if tournament.tournament_type == TournamentType.MASTERS:
            matches = list(database_matches(tournament))
            context["panels"] = match_panels(matches, tournament.year.year)
        elif tournament.tournament_type in (TournamentType.SPB_CUP, TournamentType.FINAL_A, TournamentType.VETERANS):
            context.update(playoff_context(article))
        elif tournament.tournament_type == TournamentType.SPB_CHAMPIONSHIP:
            context.update(championship_context(article))
        elif tournament.tournament_type == TournamentType.FIVES:
            context.update(fives_context(article))
        elif tournament.tournament_type == TournamentType.TRIPLES:
            context.update(triples_context(article))
        elif tournament.tournament_type in (TournamentType.DOUBLES, TournamentType.MIXED_DOUBLES):
            context.update(doubles_context(article))
        elif tournament.tournament_type == TournamentType.MIXED_FOURS:
            context.update(mixed_fours_context(article))
        elif tournament.tournament_type == TournamentType.PINS_TOTAL:
            context.update(pins_total_context(article))
        elif tournament.tournament_type == TournamentType.FINAL_B:
            context.update(final_b_context(article))
        elif tournament.tournament_type == TournamentType.ROUND_ROBIN:
            context.update(round_robin_context(article))
        return context
