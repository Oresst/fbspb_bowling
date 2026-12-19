from pathlib import PurePosixPath

from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.views.decorators.http import require_safe
from django.views.generic import TemplateView

from .models import Document, DocumentType


SECTIONS = {
    DocumentType.CHARTER: ("charter", "Уставные документы"),
    DocumentType.POLICY: ("policies", "Положения"),
    DocumentType.MINUTES: ("protocols", "Протоколы собраний"),
    DocumentType.AWARD_ORDER: ("awards", "Спортивные разряды"),
    DocumentType.ANTI_DOPING: ("anti-doping", "Антидопинг"),
}


class DocumentsView(TemplateView):
    template_name = "documents/list.html"

    def get_context_data(self, **kwargs):
        """Собирает разделы и годы без дополнительных запросов к MinIO."""
        context = super().get_context_data(**kwargs)
        sections = {
            kind: {"slug": slug, "title": title, "items": []}
            for kind, (slug, title) in SECTIONS.items()
        }
        years = set()
        documents = Document.objects.filter(type__in=SECTIONS).select_related("year").order_by("-year__year", "-pk")
        for document in documents:
            years.add(document.year.year)
            extension = PurePosixPath(document.file_key.name).suffix[1:].upper()
            sections[document.type]["items"].append({
                "id": document.pk, "title": document.title, "year": document.year.year,
                "url": document.file_key.url, "extension": extension or "Файл",
            })
        context.update(
            sections=[section for section in sections.values() if section["items"]],
            years=sorted(years, reverse=True), total=len(documents),
        )
        return context


class RegulationsView(TemplateView):
    template_name = "documents/regulations.html"

    def get_context_data(self, **kwargs):
        """Собирает регламенты и сопутствующие документы за те же сезоны."""
        context = super().get_context_data(**kwargs)
        seasons = Document.objects.filter(type=DocumentType.REGULATION).values("year_id")
        kinds = (DocumentType.REGULATION, DocumentType.RATING, DocumentType.CALENDAR, DocumentType.MINUTES)
        documents = (
            Document.objects.filter(year_id__in=seasons, type__in=kinds)
            .select_related("year")
            .order_by("-year__year", "-pk")
        )
        groups = {}
        for document in documents:
            extension = PurePosixPath(document.file_key.name).suffix[1:].upper()
            groups.setdefault(document.year.year, []).append({
                "title": document.title,
                "url": document.file_key.url,
                "extension": extension or "Файл",
            })
        context["groups"] = groups
        return context


@require_safe
def document_section(request, section):
    """Перенаправляет старые ссылки на соответствующий раздел каталога."""
    return redirect(reverse("core:documents", query={"section": section}))


@require_safe
def document_download(request, pk):
    """Отдаёт файл с исходным именем, даже если MinIO расположен на другом домене."""
    document = get_object_or_404(Document, pk=pk, type__in=SECTIONS)
    try:
        stream = document.file_key.open("rb")
    except FileNotFoundError as error:
        raise Http404("Файл документа не найден") from error
    return FileResponse(stream, as_attachment=True, filename=document.filename or document.file_key.name)
