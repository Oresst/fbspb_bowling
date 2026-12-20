"""Tournament-scoped forms for models with composite primary keys."""
from django import forms
from django.contrib import messages
from django.contrib.admin.models import ADDITION, CHANGE, DELETION, LogEntry
from django.core import signing
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db import IntegrityError, models, transaction
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect
from django.template.response import TemplateResponse
from django.urls import reverse

from .models import Division, Game, Member, PersonalResult, Stage, StageResult, TeamRound

SECTIONS = {
    "division": (Division, ("div", "title", "team_size", "position")),
    "stage": (Stage, ("div", "code", "title", "position")),
    "stageresult": (StageResult, ("div", "stage_code", "result_no", "stage_place", "final_place", "official_total", "status")),
    "game": (Game, ("member", "div", "stage_code", "game_no", "pins", "bonus")),
    "personalresult": (PersonalResult, ("member", "div", "stage_code", "place", "official_total")),
    "teamround": (TeamRound, ("div", "stage_code", "result_no", "round_no", "pins_1", "pins_2", "pins_3", "points")),
}


def entry_form(model, event, obj, data):
    widgets = {f.name: forms.TextInput for f in model._meta.fields
               if isinstance(f, models.TextField) and not f.choices}
    cls = forms.modelform_factory(model, exclude=["tournament"], widgets=widgets)
    form = cls(data=data, instance=obj or model(tournament=event))
    for name, field in form.fields.items():
        if isinstance(field, forms.CharField) and model._meta.get_field(name).null:
            field.empty_value = None
    if model is not Division:
        divisions = event.divisions.order_by("position")
        form.fields["div"] = forms.ChoiceField(
            label="Зачёт", choices=[(d.div, f"{d.title} ({d.div})") for d in divisions],
        )
    if "member" in form.fields:
        form.fields["member"].queryset = Member.objects.filter(
            tournament=event, sportsman__isnull=False,
        ).select_related("sportsman").order_by("sportsman__name")
    if "stage_code" in form.fields:
        codes = Stage.objects.filter(tournament=event).order_by("code").values_list("code", flat=True).distinct()
        form.fields["stage_code"] = forms.ChoiceField(label="Этап", choices=[(c, c) for c in codes])
    if "roll_off" in form.fields:
        form.fields["roll_off"].help_text = "Например, 9 X 9 8. Страйк обозначается X."
    if obj:
        for field in model._meta.pk.fields:
            if field.name in form.fields:
                form.fields[field.name].disabled = True
    return form


def results_view(model_admin, request, event_id, section):
    event = get_object_or_404(model_admin.get_queryset(request), pk=event_id)
    if not model_admin.has_view_permission(request, event):
        raise PermissionDenied
    if section not in SECTIONS:
        raise Http404
    model, columns = SECTIONS[section]

    def allowed(action, key=section):
        return request.user.has_perm(f"tournaments.{action}_{key}")

    def section_url(key):
        return reverse("admin:tournament_results", args=[event.pk, key])

    tabs = [(section_url(key), item._meta.verbose_name_plural)
            for key, (item, _) in SECTIONS.items() if allowed("view", key) or allowed("change", key)]
    if not tabs:
        raise PermissionDenied
    if not (allowed("view") or allowed("change")):
        if request.method == "GET" and section == "division":
            return redirect(tabs[0][0])
        raise PermissionDenied

    rows = model.objects.filter(tournament=event).order_by("pk")
    if "member" in columns:
        rows = rows.select_related("member__sportsman")
    token = request.GET.get("edit")
    obj = None
    if token:
        try:
            pk = signing.loads(token, salt=section)
        except signing.BadSignature as exc:
            raise Http404 from exc
        obj = get_object_or_404(rows, pk=tuple(pk))

    deleting = request.POST.get("action") == "delete"
    can_save = allowed("change" if obj else "add")
    can_delete = bool(obj and allowed("delete"))
    form = entry_form(model, event, obj, request.POST if request.method == "POST" else None)
    if request.method == "POST":
        if not (can_delete if deleting else can_save):
            raise PermissionDenied
        if deleting or form.is_valid():
            try:
                with transaction.atomic():
                    if deleting:
                        flag = DELETION
                        record = obj
                    else:
                        flag = CHANGE if obj else ADDITION
                        record = form.save(commit=False)
                        record.save(force_insert=not obj, force_update=bool(obj))
                    LogEntry.objects.log_actions(
                        user_id=request.user.pk, queryset=[record], action_flag=flag,
                        change_message=f"{event.name} · {record.pk}",
                    )
                    if deleting:
                        record.delete()
            except IntegrityError:
                form.add_error(None, "Проверьте уникальность записи, зачёт, этап, номер результата и связанные данные.")
            else:
                messages.success(request, "Запись удалена." if deleting else "Запись сохранена.")
                return redirect(request.path)

    hint = ""
    if model is not Division and not form.fields["div"].choices:
        hint = "Сначала добавьте зачёт в разделе «Зачёты»."
    elif "stage_code" in form.fields and not form.fields["stage_code"].choices:
        hint = "Сначала добавьте этап в разделе «Этапы»."
    elif "member" in form.fields and not form.fields["member"].queryset.exists():
        hint = "Сначала добавьте участника турнира."
    page = Paginator(rows, 40).get_page(request.GET.get("page"))
    entries = []
    for row in page:
        values = [getattr(row, f"get_{key}_display", lambda: getattr(row, key))() for key in columns]
        entries.append((signing.dumps(row.pk, salt=section), values))
    return TemplateResponse(request, "admin/tournament_results.html", {
        **model_admin.admin_site.each_context(request),
        "title": f"{event.name} · {model._meta.verbose_name_plural}",
        "event": event, "tabs": tabs, "page": page, "entries": entries,
        "columns": [model._meta.get_field(k).verbose_name for k in columns],
        "hint": hint, "form": form, "editing": bool(obj), "can_save": can_save, "can_delete": can_delete,
    })
