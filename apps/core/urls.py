from django.urls import path

from apps.athletes.views import ProfileView, RatingView, StatisticView
from apps.news.views import ArchiveNewsView, NewsDetailView, NewsView
from apps.tournaments.views import ResultsView
from .views import CalendarView, ContactsView, HomeView, LeadershipView

app_name = "core"
urlpatterns = [
    path("", HomeView.as_view(), name="home"),
    path("news/", NewsView.as_view(), name="news"),
    path("news/archive/<int:pk>/", ArchiveNewsView.as_view(), name="archive_news"),
    path("news/<int:pk>/", NewsDetailView.as_view(), name="news_detail"),
    path("calendar/", CalendarView.as_view(), name="calendar"),
    path("results/", ResultsView.as_view(), name="results"),
    path("rating/", RatingView.as_view(), name="rating"),
    path("statistic/", StatisticView.as_view(), name="statistic"),
    path("profile/<int:pk>/", ProfileView.as_view(archived=True), name="profile"),
    path("profile/db/<int:pk>/", ProfileView.as_view(), name="athlete_profile"),
    path("contacts/", ContactsView.as_view(), name="contacts"),
    path("leadership/", LeadershipView.as_view(), name="leadership"),
]
