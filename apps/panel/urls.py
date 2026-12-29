from django.contrib.auth.views import LogoutView
from django.urls import path

from . import views

app_name = "panel"
urlpatterns = [
    path("login/", views.PanelLogin.as_view(), name="login"),
    path("logout/", LogoutView.as_view(next_page="panel:login"), name="logout"),
    path("", views.Documents.as_view(), name="documents"),
    path("documents/new/", views.DocumentCreate.as_view(), name="document_create"),
    path("documents/<int:pk>/edit/", views.DocumentUpdate.as_view(), name="document_edit"),
    path("documents/<int:pk>/delete/", views.DocumentDelete.as_view(), name="document_delete"),
    path("news/", views.NewsList.as_view(), name="news"),
    path("news/new/", views.NewsCreate.as_view(), name="news_create"),
    path("news/preview/", views.NewsPreview.as_view(), name="news_preview"),
    path("news/<int:pk>/edit/", views.NewsUpdate.as_view(), name="news_edit"),
    path("holidays/", views.Holidays.as_view(), name="holidays"),
    path("server/", views.Server.as_view(), name="server"),
    path("backups/", views.Backups.as_view(), name="backups"),
]
