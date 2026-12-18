import json

from django.core.serializers.json import DjangoJSONEncoder
from django.views.generic import TemplateView

from .profiles import get_profile
from .standings import get_standings
from .statistics import get_statistics


class RatingView(TemplateView):
    template_name = "athletes/rating.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        year, seasons, standings = get_standings(self.request.GET.get("year"))
        context["year"] = year
        context["seasons"] = seasons
        context["events"] = standings["events"]
        context["from_archive"] = standings["from_archive"]
        context["rating_data"] = json.dumps(
            standings, cls=DjangoJSONEncoder, ensure_ascii=False, separators=(",", ":"),
        )
        return context


class StatisticView(TemplateView):
    template_name = "athletes/statistic.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        year, seasons, statistics = get_statistics(self.request.GET.get("year"))
        context["year"] = year
        context["seasons"] = seasons
        context["statistics_data"] = json.dumps(statistics, ensure_ascii=False, separators=(",", ":"))
        return context


class ProfileView(TemplateView):
    template_name = "athletes/profile.html"
    archived = False

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(get_profile(kwargs["pk"], self.request.GET.get("year"), self.archived))
        return context
