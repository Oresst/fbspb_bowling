from django.urls import path

from .views import HomeView, LeadershipView

app_name = "core"
urlpatterns = [
    path("", HomeView.as_view(), name="home"),
    path("leadership/", LeadershipView.as_view(), name="leadership"),
]
