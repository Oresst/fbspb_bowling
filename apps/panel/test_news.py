from datetime import date, datetime, timedelta
from io import BytesIO
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.files.storage import default_storage
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from PIL import Image

from apps.core.models import Year
from apps.news.models import News
from apps.tournaments.models import Tournament, TournamentType


def cover_file():
    image = Image.new("RGB", (436, 400), "red")
    image.paste("blue", (0, 200, 436, 400))
    buffer = BytesIO()
    image.save(buffer, "PNG")
    return SimpleUploadedFile("cover.png", buffer.getvalue(), content_type="text/html")


@override_settings(STORAGES={
    "default": {"BACKEND": "django.core.files.storage.InMemoryStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
})
class PanelNewsTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = get_user_model().objects.create_superuser(username="manager")
        cls.list_url = reverse("panel:news")
        cls.create = reverse("panel:news_create")
        cls.preview = reverse("panel:news_preview")

    def setUp(self):
        self.client.force_login(self.admin)

    def test_months_years_and_unpublished(self):
        self.assertContains(self.client.get("/panel/"), 'href="/panel/news/"')
        self.assertContains(self.client.get(self.list_url), "Новостей пока нет")
        for day, title in [
            (datetime(2025, 1, 15), "Прошлый год"),
            (datetime(2026, 1, 1, 0, 30), "Новый год"),
            (datetime(2026, 1, 5), "Праздники"),
            (datetime(2026, 2, 1), "Февральская новость"),
        ]:
            News.objects.create(title=title, published_at=timezone.make_aware(day))
        draft = News.objects.create(title="Без публикации")
        planned = News.objects.create(title="Анонс", published_at=timezone.now() + timedelta(days=800))
        response = self.client.get(self.list_url)
        self.assertContains(response, "Найдено 6")
        self.assertContains(response, 'class="edit-news"', count=6)
        self.assertContains(response, "Январь 2026", count=1)
        self.assertContains(response, '<time datetime="2026-01-01">01.01.2026</time>')
        self.assertContains(response, "Январь 2025")
        self.assertContains(response, "Без даты")
        for status in ("Черновик", "Запланировано", "Опубликовано"):
            self.assertNotContains(response, status)
        for article in (draft, planned):
            self.assertNotContains(response, f'href="/news/{article.pk}/"')
        filtered = self.client.get(self.list_url, {"year": "2026"})
        self.assertContains(filtered, 'value="2026" selected')
        self.assertContains(filtered, "Найдено 3")
        self.assertNotContains(filtered, "Прошлый год")
        self.assertNotContains(filtered, "Без даты")
        self.assertEqual([n.title for n in filtered.context["object_list"]],
                         ["Февральская новость", "Праздники", "Новый год"])
        self.assertContains(self.client.get(self.list_url, {"year": "invalid"}), "Найдено 6")

    def test_preview_matches_public_article_without_saving(self):
        text = ("## Программа\n**Встреча** и *обсуждение*\n\n"
                "[Сайт](https://example.org)\n<script>alert(1)</script>\n"
                "[опасно](javascript:alert(1))\n\n• Текст")
        data = {"title": "Объявление", "description": text, "published_at": "2024-02-01T12:30",
                "tournament": 42, "views_count": 400}
        preview = self.client.post(self.preview, data).json()["html"]
        self.assertIn("<strong>Встреча</strong>", preview)
        self.assertIn("<em>обсуждение</em>", preview)
        self.assertIn('<a href="https://example.org">Сайт</a>', preview)
        self.assertIn("<li>Текст</li>", preview)
        self.assertNotIn("<script>", preview)
        self.assertNotIn('href="javascript:', preview)
        self.assertFalse(News.objects.exists())
        self.assertRedirects(self.client.post(self.create, data), self.list_url)
        article = News.objects.get()
        self.assertIsNone(article.tournament_id)
        self.assertFalse(article.cover_key)
        self.assertEqual(article.views_count, 0)
        self.assertEqual(article.description, text)
        self.assertContains(self.client.get(reverse("core:news_detail", args=[article.pk])), preview)
        self.assertEqual(self.client.post(self.preview, {"short_description": text, "description": text}).json()["html"], "")

    def test_creation_time_is_automatic_and_unchanged_on_edit(self):
        page = self.client.get(self.create)
        self.assertContains(page, "системную обложку")
        self.assertContains(page, "Предпросмотр")
        self.assertContains(page, "Markdown")
        self.assertContains(page, '<details class="markdown-help" open>')
        self.assertNotContains(page, 'name="tournament"')
        self.assertNotContains(page, 'name="published_at"')
        self.assertNotContains(page, "черновик")
        before = timezone.now()
        data = {"title": "Новая запись", "published_at": "2099-04-12T10:05"}
        self.assertRedirects(self.client.post(self.create, data), self.list_url)
        article = News.objects.get()
        created = article.published_at
        self.assertLessEqual(before, created)
        self.assertLessEqual(created, timezone.now())
        self.assertContains(Client().get("/news/"), "Новая запись")
        year = timezone.localdate(created).year
        url = reverse("panel:news_edit", args=[article.pk]) + f"?year={year}"
        edit_page = self.client.get(url)
        self.assertNotContains(edit_page, 'name="published_at"')
        self.assertContains(edit_page, '<details class="markdown-help" open>')
        self.assertRedirects(self.client.post(url, {"title": "Объявление", "published_at": ""}),
                             self.list_url + f"?year={year}")
        article.refresh_from_db()
        self.assertEqual(article.published_at, created)
        self.assertContains(Client().get("/news/"), "Объявление")

    def test_edit_button_preserves_year_and_tournament(self):
        event = Tournament.objects.create(
            year=Year.objects.create(year=2025), name="Кубок", venue="СПб", tournament_type=TournamentType.MASTERS,
            starts_on=date(2025, 2, 2), ends_on=date(2025, 2, 2),
        )
        article = News.objects.create(title="Итоги", tournament=event, published_at=timezone.now())
        edit = reverse("panel:news_edit", args=[article.pk])
        response = self.client.get(self.list_url)
        self.assertContains(response, "Итоги")
        self.assertContains(response, 'aria-label="Редактировать «Итоги»"')
        year = timezone.localdate(article.published_at).year
        filtered = self.client.get(self.list_url, {"year": year})
        self.assertContains(filtered, f'href="{edit}?year={year}"')
        page = self.client.get(edit)
        self.assertContains(page, 'value="Итоги"')
        self.assertNotContains(page, 'name="tournament"')
        data = {"title": "Итоги кубка", "tournament": "", "tournament_id": "", "views_count": 50}
        self.assertRedirects(self.client.post(edit, data), self.list_url)
        updated = News.objects.get(pk=article.pk)
        self.assertEqual(updated.title, "Итоги кубка")
        self.assertEqual(updated.tournament_id, event.pk)
        self.assertEqual(updated.published_at, article.published_at)
        self.assertEqual(updated.views_count, article.views_count)

    def test_cropped_cover_and_clear(self):
        response = self.client.post(self.create, {
            "title": "Фото", "cover_key": cover_file(), "crop_x": "0", "crop_y": "1", "zoom": "2",
        })
        self.assertRedirects(response, self.list_url)
        article = News.objects.get()
        self.assertTrue(article.cover_key.name.endswith(".webp"))
        with Image.open(article.cover_key) as cover:
            self.assertEqual(cover.size, (218, 100))
            self.assertGreater(cover.getpixel((109, 50))[2], 240)
        edit = reverse("panel:news_edit", args=[article.pk])
        self.assertContains(self.client.get(edit), article.cover_key.url)
        self.assertRedirects(self.client.post(edit, {"title": "Новость"}), self.list_url)
        self.assertEqual(News.objects.get().cover_key.name, article.cover_key.name)
        self.assertRedirects(self.client.post(edit, {"title": "Новость", "remove_cover": "on"}), self.list_url)
        self.assertFalse(News.objects.get().cover_key)

    def test_upload_and_crop_errors(self):
        for data in ({"cover_key": SimpleUploadedFile("wrong.png", b"<html>")},
                     {"cover_key": cover_file(), "crop_y": -1}, {"cover_key": cover_file(), "zoom": 10}):
            self.assertTrue(self.client.post(self.create, {"title": "Фото", **data}).context["form"].errors)
        with patch.object(default_storage, "save", side_effect=OSError), self.assertLogs("apps.panel.views"):
            response = self.client.post(self.create, {"title": "Фото", "cover_key": cover_file()})
        self.assertContains(response, "Не удалось загрузить обложку")
        self.assertFalse(News.objects.exists())

    def test_csrf(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.admin)
        for url in (self.preview, self.create):
            self.assertEqual(client.post(url, {"title": "Объявление"}).status_code, 403)
