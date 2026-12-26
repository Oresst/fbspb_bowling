from django.contrib import admin
from django.urls import include, path

from apps.tournaments.calendar_api import import_calendar
from apps.tournaments.results_api import import_results

urlpatterns = [
    path("api/tournaments/<int:tournament_id>/results/", import_results, name="import_results"),
    path("api/calendar/", import_calendar, name="import_calendar"),
    path("admin/", admin.site.urls),
    path("panel/", include("apps.panel.urls")),
    path("", include("apps.core.urls")),
]
