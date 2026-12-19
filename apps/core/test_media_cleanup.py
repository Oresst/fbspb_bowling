from datetime import date
from unittest.mock import patch

from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.db import transaction
from django.test import TransactionTestCase, override_settings

from apps.documents.models import Document, DocumentType
from apps.news.models import News
from apps.tournaments.models import Tournament

from .models import Year


@override_settings(STORAGES={"default": {"BACKEND": "django.core.files.storage.InMemoryStorage"}})
class MediaCleanupTests(TransactionTestCase):
    def setUp(self):
        self.year = Year.objects.create(year=2026)
        self.doc = Document.objects.create(
            year=self.year, type=DocumentType.RATING, title="Рейтинг",
            file_key=ContentFile(b"old", name="rating.pdf"),
        )
        self.key = self.doc.file_key.name

    def test_delete_waits_for_commit(self):
        with transaction.atomic():
            self.doc.delete()
            self.assertTrue(default_storage.exists(self.key))
        self.assertFalse(default_storage.exists(self.key))

    def test_rollback_preserves_file_on_delete_and_replacement(self):
        for action in ("delete", "replace"):
            with self.subTest(action=action):
                with transaction.atomic():
                    doc = Document.objects.get(pk=self.doc.pk)
                    if action == "delete":
                        doc.delete()
                    else:
                        doc.file_key = ContentFile(b"new", name="new.pdf")
                        doc.save()
                    transaction.set_rollback(True)
                self.doc.refresh_from_db()
                self.assertEqual(self.doc.file_key.name, self.key)
                self.assertTrue(default_storage.exists(self.key))

    def test_replacement_keeps_new_file(self):
        with transaction.atomic():
            self.doc.file_key = ContentFile(b"new", name="rating.pdf")
            self.doc.save()
            self.assertTrue(default_storage.exists(self.key))
        self.assertFalse(default_storage.exists(self.key))
        self.assertEqual(self.doc.file_key.read(), b"new")

    def test_bulk_delete_keeps_shared_file_until_last_reference_is_cleared(self):
        other = Document.objects.create(
            year=self.year, type=DocumentType.RATING, title="Копия",
            file_key=ContentFile(b"second", name="second.pdf"),
        )
        with transaction.atomic():
            Document.objects.all().delete()
            news = News.objects.create(title="Обложка", cover_key=self.key)
            event = Tournament.objects.create(
                year=self.year, name="Кубок", venue="СПб", tournament_type="pins_total",
                starts_on=date(2026, 1, 1), ends_on=date(2026, 1, 1),
                pdf_key=self.key, pdf_filename="rating.pdf",
            )
        self.assertFalse(default_storage.exists(other.file_key.name))
        self.assertTrue(default_storage.exists(self.key))
        news.cover_key = None
        news.save()
        self.assertTrue(default_storage.exists(self.key))
        event.pdf_key = None
        event.save()
        event.refresh_from_db()
        self.assertIsNone(event.pdf_filename)
        self.assertFalse(default_storage.exists(self.key))

    def test_same_key_and_partial_save_do_not_delete_file(self):
        with patch.object(default_storage, "delete") as delete:
            self.doc.save()
            self.doc.file_key = "unsaved.pdf"
            self.doc.title = "Новое название"
            self.doc.save(update_fields=["title"])
            delete.assert_not_called()
            self.doc.delete()
            delete.assert_called_once_with(self.key)

    def test_storage_failure_is_logged_after_commit(self):
        with patch.object(default_storage, "delete", side_effect=OSError("offline")):
            with self.assertLogs("apps.core.media_cleanup", level="ERROR") as logs:
                self.doc.delete()
        self.assertIn(self.key, logs.output[0])
        self.assertFalse(Document.objects.exists())
