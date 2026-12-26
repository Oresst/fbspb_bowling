import os
import time
from pathlib import Path
from tempfile import TemporaryDirectory

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from apps.core.models import Year
from apps.documents.models import Document, DocumentType
from deploy.backup_index import publish


@override_settings(
    PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"],
    STORAGES={
        "default": {"BACKEND": "django.core.files.storage.InMemoryStorage"},
        "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
    },
)
class PanelTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        users = get_user_model().objects
        cls.admin = users.create_superuser(username="manager", password="test-password")
        cls.staff = users.create_user(username="editor", password="test-password", is_staff=True)
        cls.view_doc = Permission.objects.get(content_type__app_label="documents", codename="view_document")

    def test_anonymous_redirect_and_post_login_logout(self):
        for page in ("documents", "server", "backups"):
            url = reverse("panel:" + page)
            self.assertRedirects(self.client.get(url), "/panel/login/?next=" + url)
        self.assertEqual(Client(enforce_csrf_checks=True).post("/panel/login/").status_code, 403)
        data = {"username": "manager", "password": "test-password", "next": "/panel/server/"}
        self.assertRedirects(self.client.post("/panel/login/", data), "/panel/server/")
        self.assertEqual(self.client.get("/panel/logout/").status_code, 405)
        self.assertRedirects(self.client.post("/panel/logout/"), "/panel/login/")
        self.assertRedirects(self.client.get("/panel/"), "/panel/login/?next=/panel/")

    def test_staff_without_permission_denied_and_no_external_redirect(self):
        data = {"username": "editor", "password": "test-password", "next": "https://example.org/"}
        self.assertContains(self.client.post("/panel/login/", data), "Не удалось войти")
        self.assertNotIn("_auth_user_id", self.client.session)
        self.staff.user_permissions.add(self.view_doc)
        self.assertRedirects(self.client.post("/panel/login/", data), "/panel/")
        response = self.client.get("/panel/")
        self.assertNotContains(response, "/panel/server/")
        self.assertNotContains(response, "/panel/backups/")
        self.assertContains(response, "Документов пока нет")
        for url in ("/panel/server/", "/panel/backups/"):
            self.assertEqual(self.client.get(url).status_code, 403)
        self.staff.is_staff = False
        self.staff.save()
        self.assertEqual(self.client.get("/panel/").status_code, 403)

    def test_document_filters_and_pagination(self):
        self.client.force_login(self.admin)
        season = Year.objects.create(year=2026)
        old = Year.objects.create(year=2025)
        for year, kind, title in [
            (season, DocumentType.CHARTER, "Старое название"),
            (old, DocumentType.REGULATION, "Другой год"),
            (season, DocumentType.REGULATION, "Другой файл"),
        ]:
            Document.objects.create(year=year, type=kind, title=title, file_key="other.pdf",
                                    filename="other.pdf" if year == season and kind == DocumentType.REGULATION else "cup.pdf")
        for i in range(21):
            Document.objects.create(year=season, type=DocumentType.REGULATION, title=f"Турнир {i}",
                                    file_key=f"files/{i}.pdf", filename="Cup.pdf")
        query = {"type": "regulation", "year": "2026", "q": "cup"}
        response = self.client.get("/panel/", query)
        self.assertContains(response, "Найдено 21")
        self.assertContains(response, "<strong>Турнир ", count=20)
        self.assertContains(response, "page=2")
        self.assertContains(response, 'value="2026" selected')
        self.assertContains(response, 'value="regulation" selected')
        self.assertContains(self.client.get("/panel/", {**query, "page": 2}), "<strong>Турнир ", count=1)
        self.assertContains(self.client.get("/panel/", {"q": "Другой год"}), "Найдено 1")
        self.assertContains(self.client.get("/panel/", {"q": "nothing"}), "Ничего не найдено")

    def test_server_is_private(self):
        self.client.force_login(self.admin)
        response = self.client.get("/panel/server/")
        self.assertContains(response, "PostgreSQL")
        self.assertContains(response, "Версия сайта")
        self.assertIn("no-store", response["Cache-Control"])

    def test_backup_inventory(self):
        self.client.force_login(self.admin)
        url = reverse("panel:backups")
        with TemporaryDirectory() as directory:
            root = Path(directory)
            archives = root / "backups"
            archives.mkdir()
            index = root / "backup-index/index.json"
            with self.settings(BACKUP_INDEX=index):
                self.assertContains(self.client.get(url), "Список копий не подключён")
                publish(root)
                self.assertContains(self.client.get(url), "Архивы не найдены")
                for name in (".fbspb.partial", "fbspb-2026-02-30.dump", "other.dump"):
                    (archives / name).write_bytes(b"ignore")
                (archives / "fbspb-2026-01-01.dump").touch()
                dump = archives / "fbspb-2026-01-02.dump"
                dump.write_bytes(b"private contents")
                (archives / "fbspb-2026-01-03.dump").symlink_to(dump)
                os.utime(dump, (time.time(), time.time() - 2 * 86400))
                publish(root)
                response = self.client.get(url)
                self.assertContains(response, dump.name)
                self.assertContains(response, "старше 26 часов")
                self.assertNotContains(response, "private contents")
                self.assertEqual(len(response.context["backups"]), 1)
                self.assertEqual(response.context["total_bytes"], dump.stat().st_size)
                self.assertNotIn("private contents", index.read_text())
                index.write_text("{")
                self.assertContains(self.client.get(url), "Не удалось прочитать список")

    def test_local_inventory_is_separate_from_archives(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            publish(root, local=True)
            (root / "backups/fbspb-2026-01-01.dump").write_bytes(b"private contents")
            publish(root, local=True)
            index = root / "backups/index/index.json"
            self.assertEqual(list(index.parent.iterdir()), [index])
            self.assertIn("fbspb-2026-01-01.dump", index.read_text())
            self.assertNotIn("private contents", index.read_text())
