import json
from functools import cached_property
from operator import itemgetter

from django.core.serializers.json import DjangoJSONEncoder
from django.http import JsonResponse
from django.utils import timezone
from django.utils.dates import MONTHS
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_safe
from django.views.generic import TemplateView

from apps.athletes.standings import get_standings, has_deductions
from apps.documents.models import Document, DocumentType
from apps.news.catalog import archive, archive_card, database_card, published_news
from apps.tournaments.models import Calendar
from .models import HolidaySettings


@never_cache
@require_safe
def holiday_settings(request):
    theme = HolidaySettings.for_theme(HolidaySettings.Theme.NEW_YEAR)
    return JsonResponse({"new_year": theme.enabled})


class CalendarContextMixin:
    @cached_property
    def today(self):
        return timezone.localdate()

    def get_tournaments(self) -> str:
        entries = (
            Calendar.objects.filter(year__year=self.today.year)
            .select_related("regulation")
            .order_by("starts_on", "ends_on", "id")
        )
        tournaments = [
            {
                "name": entry.name,
                "venue": entry.venue,
                "starts_on": entry.starts_on,
                "ends_on": entry.ends_on,
                "regulation_url": entry.regulation.file_key.url if entry.regulation else None,
            }
            for entry in entries
        ]
        return json.dumps(tournaments, cls=DjangoJSONEncoder, ensure_ascii=False)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        context["tournament_data"] = self.get_tournaments()
        context["today"] = self.today
        context["months"] = [
            (self.today.replace(month=number, day=1), label)
            for number, label in MONTHS.items()
        ]

        return context


class HomeView(CalendarContextMixin, TemplateView):
    template_name = "core/home.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        _, _, standings = get_standings(None)
        context["has_deductions"] = has_deductions(standings["events"])
        context["rating_groups"] = [
            (title, sorted(standings[gender], key=itemgetter("rating_rank"))[:8])
            for gender, title in (("male", "Мужчины"), ("female", "Женщины"))
        ]
        cards = [database_card(item) for item in published_news()[:3]]
        context["latest_news"] = cards or [archive_card(item) for item in archive()[:3]]
        return context


class CalendarView(CalendarContextMixin, TemplateView):
    template_name = "core/calendar.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["calendar_document"] = (
            Document.objects.filter(year__year=self.today.year, type=DocumentType.CALENDAR)
            .order_by("-pk")
            .first()
        )
        return context


class GoalsView(TemplateView):
    template_name = "core/goals.html"


class LeadershipView(TemplateView):
    template_name = "core/leadership.html"


class ContactsView(TemplateView):
    template_name = "core/contacts.html"


class CookiesView(TemplateView):
    template_name = "core/cookies.html"


class PaymentView(TemplateView):
    template_name = "core/payment.html"
