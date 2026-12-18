from django.contrib import admin
from django.urls import include, path

from apps.tournaments.calendar_api import import_calendar

urlpatterns = [
    path("api/calendar/", import_calendar, name="import_calendar"),
    path("admin/", admin.site.urls),
    path("", include("apps.core.urls")),
]
