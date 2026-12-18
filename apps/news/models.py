from django.db import models

from apps.core.storage import MediaFileField, news_cover_path


class News(models.Model):
    tournament = models.ForeignKey(
        "tournaments.Tournament", models.PROTECT, null=True, blank=True,
        verbose_name="Турнир", related_name="news", db_index=False,
    )
    title = models.TextField("Заголовок")
    short_description = models.TextField("Краткое описание", blank=True, default="", db_default="")
    description = models.TextField("Текст новости", blank=True, default="", db_default="")
    views_count = models.PositiveBigIntegerField("Просмотры", default=0, db_default=0)
    cover_key = MediaFileField("Обложка", upload_to=news_cover_path, null=True, blank=True)
    published_at = models.DateTimeField("Дата публикации", null=True, blank=True)

    class Meta:
        verbose_name = "новость"
        verbose_name_plural = "Новости"
        db_table = "news"
        indexes = [models.Index(fields=["tournament"], name="news_by_tournament")]

    def __str__(self):
        return self.title
