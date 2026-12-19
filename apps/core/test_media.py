import os
from datetime import date
from unittest import skipUnless
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from botocore.exceptions import ClientError
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.test import TestCase
from django.utils import timezone

from apps.documents.models import Document, DocumentType
from apps.news.models import News
from apps.tournaments.models import Tournament

from .models import Year


@skipUnless(os.getenv("TEST_MINIO") == "1", "Set TEST_MINIO=1 for the local MinIO integration test")
class MinioTests(TestCase):
    def test_media(self):
        year = Year.objects.create(year=2026)
        event = Tournament(
            year=year, name="Турнир", venue="СПб", tournament_type="pins_total",
            starts_on=date(2026, 1, 1), ends_on=date(2026, 1, 1),
        )
        event.full_clean()
        event.save()
        upload_year = timezone.localdate().year
        cases = [
            (event, "pdf_key", "2026/protocols", "pdf_filename"),
            (News(title="Новость"), "cover_key", f"{upload_year}/news", None),
        ]
        document_year = Year.objects.create(year=2025)
        for kind in DocumentType.values:
            document = Document(year=document_year, type=kind, title="Документ")
            cases.append((document, "file_key", f"2025/{kind}", "filename"))
        for obj, field, prefix, original in cases:
            with self.subTest(field=field):
                filename = "Кубок 2026.pdf" if original else "Фото.jpg"
                payload = prefix.encode()
                setattr(obj, field, ContentFile(payload, name=filename))
                try:
                    obj.full_clean()
                    obj.save()
                    obj.refresh_from_db()
                    media = getattr(obj, field)
                    key = media.name
                    self.assertTrue(key.startswith(prefix + "/"))
                    if original:
                        self.assertEqual(getattr(obj, original), filename)
                    with media.open("rb") as stream:
                        self.assertEqual(stream.read(), payload)
                    with urlopen(media.url, timeout=5) as response:
                        self.assertEqual(response.read(), payload)
                    self.assertNotIn("?", media.url)
                    self.assertEqual(media.url, default_storage.url(key))
                    for method in ("PUT", "DELETE"):
                        request = Request(media.url, method=method, data=b"x" if method == "PUT" else None)
                        with self.assertRaises(HTTPError) as error:
                            urlopen(request, timeout=5)
                        self.assertEqual(error.exception.code, 403)
                    if field == "pdf_key":
                        media.delete()
                        obj.refresh_from_db()
                        self.assertIsNone(obj.pdf_filename)
                        self.assertFalse(obj.pdf_key)
                finally:
                    media = getattr(obj, field)
                    if media and media._committed:
                        media.delete(save=False)
                self.assertFalse(default_storage.exists(key))

    def test_cover_cleanup_after_bulk_delete(self):
        cover = ContentFile(b"image", name="cover.jpg")
        first = News.objects.create(title="Объявление", cover_key=cover)
        key = first.cover_key.name
        self.addCleanup(default_storage.delete, key)
        second = News.objects.create(title="Копия", cover_key=key)
        with self.captureOnCommitCallbacks(execute=True):
            News.objects.filter(pk=first.pk).delete()
        self.assertTrue(default_storage.exists(key))
        with self.captureOnCommitCallbacks(execute=True):
            second.cover_key = None
            second.save()
            self.assertTrue(default_storage.exists(key))
        self.assertFalse(default_storage.exists(key))

    def test_anonymous_listing_denied(self):
        with self.assertRaises(HTTPError) as error:
            urlopen(default_storage.url("probe").rsplit("/", 1)[0] + "?list-type=2", timeout=5)
        self.assertEqual(error.exception.code, 403)

    def test_app_listing_denied(self):
        with self.assertRaises(ClientError) as error:
            default_storage.connection.meta.client.list_objects_v2(Bucket=default_storage.bucket_name)
        self.assertEqual(error.exception.response["ResponseMetadata"]["HTTPStatusCode"], 403)

    def test_admin_upload(self):
        from django.contrib.auth.models import User
        from django.core.files.uploadedfile import SimpleUploadedFile
        from django.urls import reverse

        self.client.force_login(User.objects.create_superuser(username="upload-test"))
        year = Year.objects.create(year=2026)
        cases = [
            (Tournament, "tournaments_tournament", "pdf_key", "pdf_filename", dict(
                name="Кубок", venue="СПб", tournament_type="pins_total",
                starts_on="01.01.2026", ends_on="02.01.2026",
            )),
            (Document, "documents_document", "file_key", "filename", dict(title="Кубок", type="regulation")),
        ]
        for model, route, field, filename, data in cases:
            with self.subTest(field=field):
                data["year"] = year.pk
                data[field] = SimpleUploadedFile("Кубок.pdf", b"%PDF-1.4\n%%EOF", "application/pdf")
                response = self.client.post(reverse(f"admin:{route}_add"), data)
                self.assertEqual(response.status_code, 302)
                obj = model.objects.get()
                media = getattr(obj, field)
                self.addCleanup(default_storage.delete, media.name)
                self.assertEqual(getattr(obj, filename), "Кубок.pdf")
                self.assertTrue(default_storage.exists(media.name))
                url = reverse(f"admin:{route}_change", args=[obj.pk])
                self.assertContains(self.client.get(url), media.url)

                # Заменяем файл через форму, затем удаляем запись через админку.
                old_key = media.name
                data[field] = SimpleUploadedFile("Новый.pdf", b"%PDF-1.5\n%%EOF", "application/pdf")
                with self.captureOnCommitCallbacks(execute=True):
                    response = self.client.post(url, data)
                    self.assertEqual(response.status_code, 302)
                    obj.refresh_from_db()
                    new_key = getattr(obj, field).name
                    self.addCleanup(default_storage.delete, new_key)
                    self.assertNotEqual(old_key, new_key)
                    self.assertTrue(default_storage.exists(old_key))
                self.assertFalse(default_storage.exists(old_key))
                self.assertTrue(default_storage.exists(new_key))
                delete_url = reverse(f"admin:{route}_delete", args=[obj.pk])
                with self.captureOnCommitCallbacks(execute=True):
                    response = self.client.post(delete_url, {"post": "yes"})
                    self.assertEqual(response.status_code, 302)
                    self.assertTrue(default_storage.exists(new_key))
                self.assertFalse(model.objects.filter(pk=obj.pk).exists())
                self.assertFalse(default_storage.exists(new_key))
