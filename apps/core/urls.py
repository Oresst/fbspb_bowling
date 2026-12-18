from django.urls import path

from apps.athletes.views import RatingView, StatisticView
from apps.tournaments.views import ResultsView
from .views import CalendarView, ContactsView, HomeView, LeadershipView

app_name = "core"
urlpatterns = [
    path("", HomeView.as_view(), name="home"),
    path("calendar/", CalendarView.as_view(), name="calendar"),
    path("results/", ResultsView.as_view(), name="results"),
    path("rating/", RatingView.as_view(), name="rating"),
    path("statistic/", StatisticView.as_view(), name="statistic"),
    path("contacts/", ContactsView.as_view(), name="contacts"),
    path("leadership/", LeadershipView.as_view(), name="leadership"),
]
