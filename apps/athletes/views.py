import json

from django.core.serializers.json import DjangoJSONEncoder
from django.views.generic import TemplateView

from .standings import get_standings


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
