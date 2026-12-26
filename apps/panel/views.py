import logging
from pathlib import PurePosixPath
from urllib.parse import urlsplit

from boto3.exceptions import S3UploadFailedError
from botocore.exceptions import BotoCoreError, ClientError
from django.contrib import messages
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.mixins import PermissionRequiredMixin, UserPassesTestMixin
from django.contrib.auth.views import LoginView
from django.contrib.messages.views import SuccessMessageMixin
from django.db import transaction
from django.db.models import Q
from django.db.models.deletion import ProtectedError
from django.urls import reverse
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from django.views.generic import CreateView, DeleteView, ListView, TemplateView, UpdateView

from apps.documents.models import Document, DocumentType
from .forms import DocumentForm
from .status import backup_status, server_status

logger = logging.getLogger(__name__)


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
    redirect_authenticated_user = True

    def get_redirect_url(self):
        target = super().get_redirect_url()
        # Ссылка на саму форму в next не должна зациклить перенаправление.
        if urlsplit(target).path.rstrip("/") == self.request.path.rstrip("/"):
            return ""
        return target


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

    def paginate_queryset(self, queryset, page_size):
        # После изменения или удаления последней строки страница может исчезнуть.
        paginator = self.get_paginator(queryset, page_size)
        page = paginator.get_page(self.request.GET.get("page"))
        return paginator, page, page.object_list, page.has_other_pages()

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


class DocumentAction(PanelAccess, PermissionRequiredMixin):
    model = Document
    superuser_only = False
    http_method_names = ["get", "post", "head", "options"]

    def get_success_url(self):
        return reverse("panel:documents", query=self.request.GET)

    def get_queryset(self):
        documents = super().get_queryset()
        if self.request.method == "POST":
            return documents.select_for_update()
        return documents

    @transaction.atomic
    def post(self, request, *args, **kwargs):
        return super().post(request, *args, **kwargs)


class DocumentWrite(DocumentAction, SuccessMessageMixin):
    form_class = DocumentForm
    template_name = "panel/document_form.html"

    def form_valid(self, form):
        try:
            return super().form_valid(form)
        except (S3UploadFailedError, BotoCoreError, ClientError, OSError):
            logger.exception("Не удалось загрузить файл документа")
            form.add_error("file_key", "Не удалось загрузить файл. Выберите его снова и повторите попытку.")
            return self.form_invalid(form)


class DocumentCreate(DocumentWrite, CreateView):
    permission_required = "documents.add_document"
    success_message = "Документ «%(title)s» создан."


class DocumentUpdate(DocumentWrite, UpdateView):
    permission_required = "documents.change_document"
    success_message = "Документ «%(title)s» обновлён."


class DocumentDelete(DocumentAction, DeleteView):
    permission_required = "documents.delete_document"
    template_name = "panel/document_delete.html"

    def form_valid(self, form):
        title = self.object.title
        try:
            response = super().form_valid(form)
        except ProtectedError:
            return self.render_to_response(self.get_context_data(blocked=True), status=409)
        messages.success(self.request, f"Документ «{title}» удалён.")
        return response


class Server(PanelAccess, TemplateView):
    template_name = "panel/server.html"

    def get_context_data(self, **kwargs):
        return super().get_context_data(**kwargs, **server_status())


class Backups(PanelAccess, TemplateView):
    template_name = "panel/backups.html"

    def get_context_data(self, **kwargs):
        return super().get_context_data(**kwargs, **backup_status())
