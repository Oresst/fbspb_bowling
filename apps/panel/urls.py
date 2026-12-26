from django.contrib.auth.views import LogoutView
from django.urls import path

from . import views

app_name = "panel"
urlpatterns = [
    path("login/", views.PanelLogin.as_view(), name="login"),
    path("logout/", LogoutView.as_view(next_page="panel:login"), name="logout"),
    path("", views.Documents.as_view(), name="documents"),
    path("server/", views.Server.as_view(), name="server"),
    path("backups/", views.Backups.as_view(), name="backups"),
]
