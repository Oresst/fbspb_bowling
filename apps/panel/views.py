import logging
from pathlib import PurePosixPath
from urllib.parse import urlsplit

from boto3.exceptions import S3UploadFailedError
from botocore.exceptions import BotoCoreError, ClientError
from django.contrib import messages
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.mixins import UserPassesTestMixin
from django.contrib.auth.views import LoginView
from django.contrib.messages.views import SuccessMessageMixin
from django.db import transaction
from django.db.models import F, Q
from django.db.models.deletion import ProtectedError
from django.http import JsonResponse
from django.urls import reverse, reverse_lazy
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from django.views.generic import CreateView, DeleteView, ListView, TemplateView, UpdateView, View

from apps.core.models import HolidaySettings
from apps.documents.models import Document, DocumentType
from apps.news.information import render_information
from apps.news.models import News
from .forms import DocumentForm, NewsForm
from .status import backup_status, server_status

logger = logging.getLogger(__name__)


def can_access_panel(user):
    return user.is_active and user.is_staff and user.is_superuser


class PanelAuthenticationForm(AuthenticationForm):
    def confirm_login_allowed(self, user):
        if not can_access_panel(user):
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

    def test_func(self):
        return can_access_panel(self.request.user)


class Documents(PanelAccess, ListView):
    template_name = "panel/documents.html"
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


class PanelAction(PanelAccess):
    http_method_names = ["get", "post", "head", "options"]

    def get_queryset(self):
        items = super().get_queryset()
        return items.select_for_update() if self.request.method == "POST" else items

    @transaction.atomic
    def post(self, request, *args, **kwargs):
        return super().post(request, *args, **kwargs)


class DocumentAction(PanelAction):
    model = Document

    def get_success_url(self):
        return reverse("panel:documents", query=self.request.GET)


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
    success_message = "Документ «%(title)s» создан."


class DocumentUpdate(DocumentWrite, UpdateView):
    success_message = "Документ «%(title)s» обновлён."


class DocumentDelete(DocumentAction, DeleteView):
    template_name = "panel/document_delete.html"

    def form_valid(self, form):
        title = self.object.title
        try:
            response = super().form_valid(form)
        except ProtectedError:
            return self.render_to_response(self.get_context_data(blocked=True), status=409)
        messages.success(self.request, f"Документ «{title}» удалён.")
        return response


class NewsList(PanelAccess, ListView):
    template_name = "panel/news.html"

    def get_queryset(self):
        items = News.objects.only("title", "published_at", "views_count")
        self.years = [str(day.year) for day in items.dates("published_at", "year", order="DESC")]
        self.year = self.request.GET.get("year", "")
        if self.year in self.years:
            items = items.filter(published_at__year=self.year)
        else:
            self.year = ""
        return items.order_by(F("published_at").desc(nulls_last=True), "-pk")

    def get_context_data(self, **kwargs):
        return super().get_context_data(**kwargs, years=self.years, year=self.year, now=timezone.now())


class NewsPreview(PanelAccess, View):
    def post(self, request):
        return JsonResponse({"html": render_information(
            request.POST.get("description", ""), request.POST.get("short_description", ""),
        )})


class NewsWrite(PanelAction, SuccessMessageMixin):
    model = News
    form_class = NewsForm
    template_name = "panel/news_form.html"

    def get_success_url(self):
        year = self.request.GET.get("year")
        date = self.object.published_at
        if year and date and year == str(timezone.localdate(date).year):
            return reverse("panel:news", query={"year": year})
        return reverse("panel:news")

    def form_valid(self, form):
        try:
            return super().form_valid(form)
        except (S3UploadFailedError, BotoCoreError, ClientError, OSError):
            logger.exception("Не удалось загрузить обложку новости")
            form.add_error("cover_key", "Не удалось загрузить обложку. Выберите её снова и повторите попытку.")
            return self.form_invalid(form)


class NewsCreate(NewsWrite, CreateView):
    success_message = "Новость «%(title)s» создана."

    def form_valid(self, form):
        form.instance.published_at = timezone.now()
        return super().form_valid(form)


class NewsUpdate(NewsWrite, UpdateView):
    success_message = "Новость «%(title)s» обновлена."


class Holidays(PanelAccess, SuccessMessageMixin, UpdateView):
    template_name = "panel/holidays.html"
    model = HolidaySettings
    fields = ("enabled",)
    success_url = reverse_lazy("panel:holidays")
    success_message = "Праздничное оформление сохранено."
    http_method_names = ["get", "post", "head", "options"]

    def get_object(self, queryset=None):
        return HolidaySettings.for_theme(HolidaySettings.Theme.NEW_YEAR)


class Server(PanelAccess, TemplateView):
    template_name = "panel/server.html"

    def get_context_data(self, **kwargs):
        return super().get_context_data(**kwargs, **server_status())


class Backups(PanelAccess, TemplateView):
    template_name = "panel/backups.html"

    def get_context_data(self, **kwargs):
        return super().get_context_data(**kwargs, **backup_status())
