from pathlib import PurePosixPath

from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.mixins import UserPassesTestMixin
from django.contrib.auth.views import LoginView
from django.db.models import Q
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from django.views.generic import ListView, TemplateView

from apps.documents.models import Document, DocumentType
from .status import backup_status, server_status


def can_view_documents(user):
    return user.is_active and user.is_staff and user.has_perm("documents.view_document")


class PanelAuthenticationForm(AuthenticationForm):
    def confirm_login_allowed(self, user):
        if not can_view_documents(user):
            raise self.get_invalid_login_error()


class PanelLogin(LoginView):
    template_name = "panel/login.html"
    authentication_form = PanelAuthenticationForm
    next_page = "panel:documents"


@method_decorator(never_cache, name="dispatch")
class PanelAccess(UserPassesTestMixin):
    login_url = "panel:login"
    superuser_only = True

    def test_func(self):
        user = self.request.user
        return can_view_documents(user) and (not self.superuser_only or user.is_superuser)


class Documents(PanelAccess, ListView):
    template_name = "panel/documents.html"
    superuser_only = False
    paginate_by = 20

    def get_queryset(self):
        self.query = self.request.GET.get("q", "").strip()[:150]
        self.kind = self.request.GET.get("type", "")
        self.year = self.request.GET.get("year", "")
        documents = Document.objects.select_related("year").order_by("-year__year", "title", "pk")
        if self.query:
            documents = documents.filter(Q(title__icontains=self.query) | Q(filename__icontains=self.query))
        if self.kind in DocumentType.values:
            documents = documents.filter(type=self.kind)
        if self.year.isascii() and self.year.isdecimal() and len(self.year) == 4:
            documents = documents.filter(year__year=int(self.year))
        return documents

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        for document in context["object_list"]:
            document.extension = PurePosixPath(document.file_key.name).suffix[1:].upper() or "Файл"
        context.update(
            years=Document.objects.order_by("-year__year").values_list("year__year", flat=True).distinct(),
            types=DocumentType.choices, query=self.query, kind=self.kind, year=self.year,
        )
        return context


class Server(PanelAccess, TemplateView):
    template_name = "panel/server.html"

    def get_context_data(self, **kwargs):
        return super().get_context_data(**kwargs, **server_status())


class Backups(PanelAccess, TemplateView):
    template_name = "panel/backups.html"

    def get_context_data(self, **kwargs):
        return super().get_context_data(**kwargs, **backup_status())
