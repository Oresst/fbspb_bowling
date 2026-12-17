from django.db import models

from apps.core.storage import MediaFileField


class News(models.Model):
    tournament = models.ForeignKey(
        "tournaments.Tournament", models.PROTECT, null=True, blank=True,
        related_name="news", db_index=False,
    )
    title = models.TextField()
    short_description = models.TextField(blank=True, default="", db_default="")
    description = models.TextField(blank=True, default="", db_default="")
    views_count = models.PositiveBigIntegerField(default=0, db_default=0)
    cover_key = MediaFileField(upload_to="news/", null=True, blank=True)
    published_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "news"
        indexes = [models.Index(fields=["tournament"], name="news_by_tournament")]

    def __str__(self):
        return self.title
