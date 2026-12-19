from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import News


class NewsTests(TestCase):
    def setUp(self):
        self.url = reverse("core:news")

    def test_archive_navigation_and_pagination(self):
        self.assertContains(self.client.get(reverse("core:home")), f'href="{self.url}"', count=2)
        response = self.client.get(self.url)
        self.assertContains(response, "1–6 из 107")
        self.assertContains(response, 'class="story feature"', count=1)
        self.assertContains(response, 'class="story side"', count=2)
        self.assertNotContains(response, "Мастерс 2026")
        self.assertEqual(len(response.context["cards"]), 6)
        self.assertContains(self.client.get(self.url, {"page": 999}), "103–107 из 107")
        self.assertContains(self.client.get(self.url, {"page": -1}), "1–6 из 107")

    def test_archive_search_and_reset(self):
        response = self.client.get(self.url, {"year": 2026, "q": "четверки Чемпионат"})
        self.assertContains(response, "Чемпионат Санкт-Петербурга · Четвёрки")
        self.assertNotContains(response, 'class="story feature"')
        self.assertContains(self.client.get(self.url, {"q": "Несуществующаяфраза"}), "Сбросить фильтры")

    def test_drafts_and_future_publications_are_private(self):
        for date in (None, timezone.now() + timedelta(days=1)):
            article = News.objects.create(title="Скрытая публикация", published_at=date)
            url = reverse("core:news_detail", args=[article.pk])
            self.assertEqual(self.client.get(url).status_code, 404)
            article.refresh_from_db()
            self.assertEqual(article.views_count, 0)
        self.assertContains(self.client.get(self.url), "1–6 из 107")

    def test_only_detail_get_increments_views(self):
        article = News.objects.create(title="Статья", published_at=timezone.now(), views_count=42)
        url = reverse("core:news_detail", args=[article.pk])
        self.assertEqual(self.client.head(url).status_code, 200)
        self.assertEqual(self.client.get(self.url).context["cards"][0]["views"], 42)
        for expected in (43, 44):
            self.assertEqual(self.client.get(url).status_code, 200)
            article.refresh_from_db()
            self.assertEqual(article.views_count, expected)
            self.assertEqual(self.client.get(self.url).context["cards"][0]["views"], expected)

    def test_published_articles_replace_archive_before_filtering(self):
        now = timezone.now()
        year = timezone.localdate(now).year
        article = News.objects.create(
            title="Четвёрки", short_description="Итоги Кубка", description="<script>test</script>",
            views_count=42, published_at=now,
        )
        News.objects.create(title="Другая статья", published_at=now - timedelta(days=400))
        response = self.client.get(self.url, {"year": year, "q": "КУБКА четверки"})
        self.assertContains(response, "1–1 из 1")
        url = reverse("core:news_detail", args=[article.pk])
        self.assertContains(response, f'href="{url}"')
        self.assertNotContains(response, "Другая статья")
        self.assertContains(self.client.get(url), "&lt;script&gt;test&lt;/script&gt;")
        self.assertContains(self.client.get(self.url, {"q": "Мастерс"}), "Ничего не найдено")

    def test_information_article_with_agenda(self):
        other = News.objects.create(title="Другая новость", published_at=timezone.now())
        article = News.objects.create(
            title="Собрание федерации", short_description="Собрание федерации",
            description="Приглашаем членов федерации.\r\n\r\nПовестка дня:\n\n1. Отчёт\n2. Разное",
            published_at=timezone.now(),
        )
        response = self.client.get(reverse("core:news_detail", args=[article.pk]))
        self.assertTemplateUsed(response, "news/information.html")
        self.assertNotContains(response, 'class="venue"')
        self.assertNotContains(response, "<p>Собрание федерации</p>")
        self.assertContains(response, "<h2>Повестка дня:</h2>")
        self.assertContains(response, '<li value="2">Разное</li>')
        self.assertEqual([item["title"] for item in response.context["related"]], [other.title])

    def test_information_links_and_escaping(self):
        article = News.objects.create(
            title="Объявление", short_description="Регистрация открыта",
            description="## Контакты\n- info@example.org\n- https://example.org/\n3) <b>Текст</b>",
            published_at=timezone.now(),
        )
        response = self.client.get(reverse("core:news_detail", args=[article.pk]))
        self.assertContains(response, "<p>Регистрация открыта</p>")
        self.assertContains(response, "<h2>Контакты</h2>")
        self.assertContains(response, 'href="mailto:info@example.org"')
        self.assertContains(response, 'href="https://example.org/"')
        self.assertContains(response, '<li value="3">&lt;b&gt;Текст&lt;/b&gt;</li>')
