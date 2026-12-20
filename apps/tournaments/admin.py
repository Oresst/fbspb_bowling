from hashlib import sha256

from django import forms
from django.contrib import admin, messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.shortcuts import redirect
from django.template.response import TemplateResponse
from django.urls import path, reverse
from django.utils.html import format_html

from apps.core.admin import FederationAdmin
from .models import Calendar, Division, Member, Tournament, TournamentType
from .results_admin import results_view


@admin.register(Calendar)
class CalendarAdmin(FederationAdmin):
    list_display = ("name", "year", "starts_on", "ends_on", "venue", "regulation")
    list_filter = ("year", "starts_on")
    search_fields = ("name", "venue", "regulation__title")
    list_select_related = ("year", "regulation")
    ordering = ("-year__year", "starts_on", "id")

    def get_urls(self):
        return [
            path("clear/", self.admin_site.admin_view(self.clear_calendar),
                 name="tournaments_calendar_clear"),
        ] + super().get_urls()

    @transaction.atomic
    def clear_calendar(self, request):
        """Удаляет подтверждённый список событий за все годы независимо от фильтров."""
        if not self.has_delete_permission(request):
            raise PermissionDenied
        events = self.get_queryset(request).order_by("pk")
        if request.method == "POST":
            events = events.select_for_update()
        ids = list(events.values_list("pk", flat=True))
        snapshot = sha256(str(ids).encode()).hexdigest()
        if request.method == "POST":
            if ids and request.POST.get("snapshot") == snapshot:
                confirmed = events.filter(pk__in=ids)
                self.log_deletions(request, confirmed)
                self.delete_queryset(request, confirmed)
                self.message_user(request, f"Удалено событий календаря — {len(ids)}.")
                return redirect("admin:tournaments_calendar_changelist")
            self.message_user(request, "Список событий изменился. Проверьте его ещё раз.", messages.WARNING)

        context = {
            **self.admin_site.each_context(request),
            "title": "Удалить все события календаря?",
            "opts": self.model._meta,
            "count": len(ids),
            "snapshot": snapshot,
        }
        return TemplateResponse(request, "admin/tournaments/calendar/clear.html", context)


class TournamentForm(forms.ModelForm):
    def clean(self):
        data = super().clean()
        start, end = data.get("starts_on"), data.get("ends_on")
        if start and end and end < start:
            self.add_error("ends_on", "Дата окончания раньше даты начала.")
        year = data.get("year")
        if self.instance.pk and year and year.pk != self.instance.year_id and self.instance.rating_set.exists():
            self.add_error("year", "Сначала проверьте начисления рейтинга за этот турнир.")
        return data


@admin.register(Tournament)
class TournamentAdmin(FederationAdmin):
    form = TournamentForm
    list_display = ("name", "short_name", "id", "starts_on", "ends_on", "tournament_type", "results", "protocol")
    search_fields = ("name", "short_name", "venue")
    list_filter = ("year", "tournament_type")
    ordering = ("-starts_on", "name")
    readonly_fields = ("results", "pdf_filename", "import_info")
    fields = ("name", "short_name", "year", "tournament_type", "starts_on", "ends_on",
              "venue", "pdf_key", "pdf_filename", "import_info", "results")

    @admin.display(description="Для загрузки через API")
    def import_info(self, obj):
        if not obj or not obj.pk:
            return "Сначала сохраните турнир."
        return format_html("<code>tournament_id={} tournament_type={}</code>", obj.pk, obj.tournament_type)

    def get_urls(self):
        return [
            path("<int:event_id>/results/<str:section>/",
                 self.admin_site.admin_view(self.results_view), name="tournament_results"),
        ] + super().get_urls()

    def results_view(self, request, event_id, section):
        return results_view(self, request, event_id, section)

    @admin.display(description="Протокол")
    def protocol(self, obj):
        if obj.pdf_key:
            return format_html('<a href="{}">PDF</a>', obj.pdf_key.url)

    @admin.display(description="Результаты")
    def results(self, obj):
        if not obj.pk:
            return "Сохраните турнир, чтобы добавить зачёты и результаты."
        url = reverse("admin:tournament_results", args=[obj.pk, "division"])
        return format_html('<a href="{}">Зачёты и результаты</a>', url)


class MemberForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        event_id = self.data.get("tournament") if self.is_bound else self.initial.get("tournament")
        if not self.is_bound and event_id and str(event_id).isdecimal():
            options = Division.objects.filter(tournament_id=event_id).order_by("position")
            self.fields["div"].help_text = " · ".join(f"{d.div} — {d.title}" for d in options)
        if not self.fields["div"].help_text:
            self.fields["div"].help_text = "Введите код из раздела «Зачёты» выбранного турнира."
        self.fields["result_no"].help_text = "Для личного участия без команды оставьте номер и позицию пустыми."


    def clean(self):
        data = super().clean()
        event, code = data.get("tournament"), data.get("div")
        if event and code:
            division = Division.objects.filter(tournament=event, div=code).first()
            if not division:
                self.add_error("div", "В этом турнире нет такого зачёта.")
            elif data.get("slot") and data["slot"] > division.team_size:
                self.add_error("slot", "Позиция превышает размер команды.")
            team_only = not data.get("sportsman")
            if team_only and (event.tournament_type != TournamentType.MIXED_FOURS
                              or not division or division.team_size != 4):
                self.add_error("sportsman", "Укажите спортсмена.")
            elif team_only and (not data.get("team_name") or not data.get("result_no")
                                or data.get("slot") or data.get("grade")):
                raise ValidationError("Для команды без состава укажите только номер результата и название команды.")
            if data.get("result_no"):
                others = Member.objects.filter(tournament=event, div=code, result_no=data["result_no"])
                if others.exclude(pk=self.instance.pk).filter(sportsman__isnull=not team_only).exists():
                    raise ValidationError("Нельзя одновременно указать состав и отдельную запись команды.")
        if self.instance.pk and {"tournament", "div", "result_no", "sportsman"} & set(self.changed_data):
            if self.instance.games.exists() or self.instance.personal_results.exists():
                raise ValidationError("У участника уже есть результаты. Сначала проверьте их.")
        return data


@admin.register(Member)
class MemberAdmin(FederationAdmin):
    form = MemberForm
    list_display = ("sportsman", "tournament", "div", "team_name", "result_no", "slot", "grade")
    list_filter = ("tournament__year", "div")
    search_fields = ("sportsman__name", "team_name", "tournament__name")
    list_select_related = ("tournament", "sportsman")
    autocomplete_fields = ("sportsman", "tournament")
    fields = ("tournament", "div", "sportsman", "grade", "result_no", "slot", "team_name")
    ordering = ("-tournament__starts_on", "div", "result_no", "slot")
