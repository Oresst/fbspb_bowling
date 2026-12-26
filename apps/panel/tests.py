import os
import time
from datetime import date
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.core.files.storage import default_storage
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from apps.core.models import Year
from apps.documents.models import Document, DocumentType
from apps.tournaments.models import Calendar
from deploy.backup_index import publish
from .status import _cpu_percent, _memory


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

    def test_signed_in_user_skips_login_form(self):
        self.client.force_login(self.admin)
        login = reverse("panel:login")
        self.assertRedirects(self.client.get(login), "/panel/")
        self.assertRedirects(self.client.get(login, {"next": "/panel/server/"}), "/panel/server/")
        for target in (login, login + "?next=/panel/", "https://example.org/"):
            with self.subTest(target=target):
                self.assertRedirects(self.client.get(login, {"next": target}), "/panel/")
        self.client.post("/panel/logout/")
        self.assertContains(self.client.get(login), "Войти в панель")

    def test_panel_entry_only_on_authenticated_home(self):
        entry = 'class="panel-entry" href="/panel/"'
        self.assertNotContains(self.client.get("/"), entry)
        self.client.force_login(self.admin)
        response = self.client.get("/")
        self.assertContains(response, entry, count=1)
        header = response.content.decode().split("</header>")[0]
        self.assertLess(header.index('aria-label="YouTube"'), header.index(entry))
        self.assertNotContains(self.client.get("/documents/"), entry)
        self.client.post("/panel/logout/")
        self.assertNotContains(self.client.get("/"), entry)

    def test_account_name_uses_profile_with_login_as_fallback(self):
        self.client.force_login(self.admin)
        self.assertContains(self.client.get("/panel/"), '<span class="account-name">manager</span>')
        self.admin.first_name = "Иван"
        self.admin.last_name = "Петров"
        self.admin.save(update_fields=["first_name", "last_name"])
        self.assertContains(self.client.get("/panel/"), '<span class="account-name">Иван Петров</span>')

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

    def test_document_create_edit_replace_delete(self):
        self.client.force_login(self.admin)
        season = Year.objects.create(year=2026)
        data = {"title": "Положение", "type": DocumentType.POLICY, "year": season.pk}
        create = reverse("panel:document_create")
        response = self.client.get(create)
        self.assertContains(response, 'enctype="multipart/form-data"')
        self.assertContains(response, "Все поля обязательны")
        self.assertContains(response, " required", count=4)
        self.assertIn("file_key", self.client.post(create, data).context["form"].errors)
        self.assertFalse(Document.objects.exists())
        upload = SimpleUploadedFile("Положение.pdf", b"%PDF-1.5", content_type="text/html")
        self.assertRedirects(self.client.post(create, {**data, "file_key": upload}), "/panel/")
        doc = Document.objects.get()
        self.assertEqual(doc.filename, "Положение.pdf")
        old = doc.file_key.name
        edit = reverse("panel:document_edit", args=[doc.pk])
        delete = reverse("panel:document_delete", args=[doc.pk])
        response = self.client.get("/panel/")
        self.assertContains(response, 'class="actions-column"')
        for url in (edit, delete):
            self.assertContains(response, f'href="{url}"')
        response = self.client.get(edit)
        self.assertNotContains(response, "Все поля обязательны")
        self.assertContains(response, "Заменить файл (необязательно)")
        self.assertContains(response, "Положение.pdf")
        self.assertContains(response, "Выбрать файл")
        self.assertContains(response, "Файл не выбран")
        self.assertNotContains(response, "После сохранения файл будет доступен")
        data.update(title="Положение о кубке", year=Year.objects.create(year=2027).pk)
        self.assertRedirects(self.client.post(edit + "?q=2026", data), "/panel/?q=2026")
        doc.refresh_from_db()
        self.assertEqual((doc.title, doc.year.year), ("Положение о кубке", 2027))
        self.assertEqual(doc.file_key.name, old)
        self.assertTrue(default_storage.exists(old))
        with self.captureOnCommitCallbacks(execute=True):
            data["file_key"] = SimpleUploadedFile("Кубок.pdf", b"%PDF-1.6")
            self.assertRedirects(self.client.post(edit, data), "/panel/")
        doc.refresh_from_db()
        self.assertEqual(doc.filename, "Кубок.pdf")
        self.assertFalse(default_storage.exists(old))
        self.assertContains(self.client.get(delete), "Положение о кубке")
        self.assertEqual(self.client.delete(delete).status_code, 405)
        self.assertTrue(Document.objects.filter(pk=doc.pk).exists())
        self.assertTrue(default_storage.exists(doc.file_key.name))
        with self.captureOnCommitCallbacks(execute=True):
            self.assertRedirects(self.client.post(delete), "/panel/")
        self.assertFalse(Document.objects.exists())
        self.assertFalse(default_storage.exists(doc.file_key.name))

    def test_failed_replacement_preserves_document(self):
        self.client.force_login(self.admin)
        season = Year.objects.create(year=2026)
        doc = Document.objects.create(year=season, type="policy", title="Положение",
                                      file_key="old.pdf", filename="Исходный.pdf")
        edit = reverse("panel:document_edit", args=[doc.pk])
        data = {"year": season.pk, "type": "policy", "title": "Новая версия",
                "file_key": SimpleUploadedFile("Новый.pdf", b"%PDF-1.5")}
        with patch.object(default_storage, "save", side_effect=OSError), self.assertLogs("apps.panel.views"):
            response = self.client.post(edit, data)
        self.assertContains(response, "Не удалось загрузить файл")
        self.assertContains(response, "Исходный.pdf")
        self.assertContains(response, 'href="/old.pdf"')
        doc.refresh_from_db()
        self.assertEqual((doc.title, doc.file_key.name), ("Положение", "old.pdf"))

    def test_document_operations_require_individual_permissions(self):
        doc = Document.objects.create(year=Year.objects.create(year=2026), type="policy",
                                      title="Договор", file_key="file.pdf")
        create = reverse("panel:document_create")
        edit = reverse("panel:document_edit", args=[doc.pk])
        delete = reverse("panel:document_delete", args=[doc.pk])
        self.staff.user_permissions.add(self.view_doc)
        self.client.force_login(self.staff)
        response = self.client.get("/panel/")
        self.assertNotContains(response, "Действия")
        for url in (create, edit, delete):
            self.assertNotContains(response, f'href="{url}"')
            self.assertEqual(self.client.get(url).status_code, 403)
            self.assertEqual(self.client.post(url).status_code, 403)
        self.staff.user_permissions.add(Permission.objects.get(codename="change_document"))
        response = self.client.get("/panel/")
        self.assertContains(response, f'href="{edit}"')
        self.assertNotContains(response, f'href="{delete}"')
        self.assertEqual(self.client.get(edit).status_code, 200)
        self.assertEqual(self.client.post(delete).status_code, 403)
        csrf_client = Client(enforce_csrf_checks=True)
        csrf_client.force_login(self.admin)
        self.assertEqual(csrf_client.post(delete).status_code, 403)
        self.assertTrue(Document.objects.filter(pk=doc.pk).exists())

    def test_calendar_protects_regulation(self):
        self.client.force_login(self.admin)
        season = Year.objects.create(year=2026)
        doc = Document.objects.create(year=season, type=DocumentType.REGULATION,
                                      title="Регламент", file_key="regulation.pdf")
        Calendar.objects.create(year=season, name="Кубок", starts_on=date(2026, 1, 1),
                                ends_on=date(2026, 1, 1), venue="СПб", regulation=doc)
        data = {"title": doc.title, "type": DocumentType.POLICY, "year": season.pk}
        response = self.client.post(reverse("panel:document_edit", args=[doc.pk]), data)
        self.assertContains(response, "Регламент используется в календаре")
        url = reverse("panel:document_delete", args=[doc.pk])
        self.assertNotContains(self.client.get(url), "Удалить документ</button>")
        self.assertContains(self.client.post(url), "отвяжите его", status_code=409)
        doc.refresh_from_db()
        self.assertEqual(doc.type, DocumentType.REGULATION)

    def test_deleted_last_row_returns_to_existing_page(self):
        self.client.force_login(self.admin)
        season = Year.objects.create(year=2026)
        for i in range(21):
            doc = Document.objects.create(year=season, type="policy", title=f"Кубок {i:02}",
                                          file_key=f"cup{i}.pdf")
        url = reverse("panel:document_delete", args=[doc.pk]) + "?year=2026&page=2"
        response = self.client.post(url, follow=True)
        self.assertContains(response, "Найдено 20")
        self.assertEqual(response.context["page_obj"].number, 1)
        self.assertContains(response, 'value="2026" selected')

    @patch("apps.panel.status._cpu_percent", return_value=0)
    def test_server_is_private(self, cpu_percent):
        self.client.force_login(self.admin)
        response = self.client.get("/panel/server/")
        self.assertContains(response, "PostgreSQL")
        self.assertContains(response, "Версия сайта")
        self.assertContains(response, "Оперативная память")
        self.assertNotContains(response, "Память контейнера web")
        self.assertContains(response, "Процессор")
        self.assertContains(response, 'aria-label="Загрузка процессора" value="0"')
        self.assertIn("no-store", response["Cache-Control"])

    def test_linux_memory_and_cpu(self):
        info = "MemTotal: 4096 kB\nMemFree: 512 kB\nMemAvailable: 3072 kB\n"
        with patch.object(Path, "read_text", return_value=info):
            self.assertEqual(_memory(), {"total": 4194304, "used": 1048576, "percent": 25})
        samples = [
            StringIO("cpu 100 0 100 500 0 0 0 0 0 0\n"),
            StringIO("cpu 120 0 110 560 10 0 0 0 5 0\n"),
        ]
        with patch.object(Path, "open", side_effect=samples), patch("apps.panel.status.time.sleep"):
            self.assertEqual(_cpu_percent(), 30)

    def test_counters_unavailable(self):
        with patch.object(Path, "open", side_effect=FileNotFoundError):
            self.assertIsNone(_memory())
            self.assertIsNone(_cpu_percent())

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
