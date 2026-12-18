from django.urls import path

from .views import CalendarView, HomeView, LeadershipView

app_name = "core"
urlpatterns = [
    path("", HomeView.as_view(), name="home"),
    path("calendar/", CalendarView.as_view(), name="calendar"),
    path("leadership/", LeadershipView.as_view(), name="leadership"),
]
