import json
from functools import cached_property

from django.core.serializers.json import DjangoJSONEncoder
from django.utils import timezone
from django.utils.dates import MONTHS
from django.views.generic import TemplateView

from apps.tournaments.models import State, Tournament


class HomeView(TemplateView):
    template_name = "core/home.html"

    @cached_property
    def today(self):
        return timezone.localdate()

    def get_tournaments(self) -> str:
        tournaments = (
            Tournament.objects.filter(year__year=self.today.year, state=State.PUBLISHED)
            .order_by("starts_on", "ends_on", "id")
            .values("name", "venue", "starts_on", "ends_on")
        )
        return json.dumps(list(tournaments), cls=DjangoJSONEncoder, ensure_ascii=False)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        context["tournament_data"] = self.get_tournaments()
        context["today"] = self.today
        context["months"] = [
            (self.today.replace(month=number, day=1), label)
            for number, label in MONTHS.items()
        ]

        return context


class LeadershipView(TemplateView):
    template_name = "core/leadership.html"
