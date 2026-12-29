from django.urls import path

from apps.athletes.views import ProfileView, RatingView, StatisticView
from apps.documents.views import DocumentsView, RegulationsView, document_download, document_section
from apps.news.views import NewsDetailView, NewsView
from apps.tournaments.views import ResultsView
from .views import (
    CalendarView, ContactsView, CookiesView, GoalsView, HomeView, LeadershipView, PaymentView, holiday_settings,
)

app_name = "core"
urlpatterns = [
    path("", HomeView.as_view(), name="home"),
    path("holidays.json", holiday_settings, name="holiday_settings"),
    path("news/", NewsView.as_view(), name="news"),
    path("news/<int:pk>/", NewsDetailView.as_view(), name="news_detail"),
    path("calendar/", CalendarView.as_view(), name="calendar"),
    path("payment/", PaymentView.as_view(), name="payment"),
    path("regulations/", RegulationsView.as_view(), name="regulations"),
    path("results/", ResultsView.as_view(), name="results"),
    path("rating/", RatingView.as_view(), name="rating"),
    path("statistic/", StatisticView.as_view(), name="statistic"),
    path("profile/db/<int:pk>/", ProfileView.as_view(), name="athlete_profile"),
    path("contacts/", ContactsView.as_view(), name="contacts"),
    path("cookies/", CookiesView.as_view(), name="cookies"),
    path("documents/", DocumentsView.as_view(), name="documents"),
    path("documents/<int:pk>/download/", document_download, name="document_download"),
    path("protocols/", document_section, {"section": "protocols"}, name="protocols"),
    path("anti-doping/", document_section, {"section": "anti-doping"}, name="anti_doping"),
    path("goals/", GoalsView.as_view(), name="goals"),
    path("leadership/", LeadershipView.as_view(), name="leadership"),
]
