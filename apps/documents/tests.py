from django.core.files.base import ContentFile
from django.test import TestCase, override_settings
from django.urls import reverse

from apps.core.models import Year
from .models import Document, DocumentType


@override_settings(STORAGES={
    "default": {"BACKEND": "django.core.files.storage.InMemoryStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
})
class DocumentsTests(TestCase):
    def setUp(self):
        self.year = Year.objects.create(year=2026)
        self.url = reverse("core:documents")

    def add_document(self, kind, title):
        return Document.objects.create(
            year=self.year, type=kind, title=title, file_key=ContentFile(b"%PDF-1.6", name="Устав.pdf"),
        )

    def test_empty_page_and_navigation(self):
        response = self.client.get(self.url)
        self.assertContains(response, "Документы пока не опубликованы")
        self.assertContains(response, 'href="/documents/" aria-current="page"')
        self.assertNotContains(response, "js/documents.js")
        self.assertNotContains(response, "xn--90aa5bhn.xn--p1ai/protocols/")
        self.assertRedirects(self.client.get("/protocols/"), "/documents/?section=protocols")
        self.assertRedirects(self.client.get("/anti-doping/"), "/documents/?section=anti-doping")

    @override_settings(SITE_VERSION="2.1")
    def test_grouped_documents(self):
        for kind in DocumentType:
            self.add_document(kind, kind.label)
        with self.assertNumQueries(1):
            response = self.client.get(self.url)
        self.assertEqual(response.context["total"], 5)
        self.assertEqual(response.context["years"], [2026])
        self.assertContains(response, 'data-year="2026"', count=5)
        self.assertContains(response, "css/documents.css?version=2.1")
        self.assertContains(response, "js/documents.js?version=2.1")
        self.assertContains(response, 'data-group="anti-doping"')
        self.assertContains(response, 'data-group="protocols"')
        self.assertNotContains(response, 'class="file-title">Регламент<')

    def test_removed_document_type_is_rejected(self):
        from django.db import IntegrityError, transaction

        self.assertNotIn("covid", DocumentType.values)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Document.objects.create(year=self.year, type="covid", title="Тест", file_key="test.pdf")

    def test_file_download(self):
        doc = self.add_document(DocumentType.CHARTER, "Устав")
        url = reverse("core:document_download", args=[doc.pk])
        response = self.client.get(url)
        self.assertIn("attachment", response["Content-Disposition"])
        self.assertEqual(b"".join(response.streaming_content), b"%PDF-1.6")
        doc.file_key.storage.delete(doc.file_key.name)
        self.assertEqual(self.client.get(url).status_code, 404)
        doc.type = DocumentType.CALENDAR
        doc.save(update_fields=["type"])
        self.assertEqual(self.client.get(url).status_code, 404)

    def test_regulations_by_season(self):
        url = reverse("core:regulations")
        self.add_document(DocumentType.CALENDAR, "Календарь сезона")
        self.assertContains(self.client.get(url), "Регламенты пока не опубликованы")
        self.add_document(DocumentType.REGULATION, "Общий регламент")
        self.add_document(DocumentType.RATING, "Рейтинг")
        self.add_document(DocumentType.MINUTES, "Протокол")
        self.add_document(DocumentType.CHARTER, "Устав организации")
        self.year = Year.objects.create(year=2025)
        self.add_document(DocumentType.REGULATION, "Регламент серии")
        with self.assertNumQueries(1):
            response = self.client.get(url)
        self.assertEqual(list(response.context["groups"]), [2026, 2025])
        self.assertContains(response, 'href="/regulations/" aria-current="page"')
        self.assertContains(response, 'class="entry"', count=5)
        self.assertNotContains(response, "Устав организации")
        self.assertNotIn("архив", response.content.decode().lower())
