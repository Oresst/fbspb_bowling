from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q

from apps.core.storage import MediaFileField, document_path


class DocumentType(models.TextChoices):
    CHARTER = "charter", "Уставной документ"
    POLICY = "policy", "Положение"
    MINUTES = "minutes", "Протокол собрания"
    REGULATION = "regulation", "Регламент"
    AWARD_ORDER = "award_order", "Приказ о присвоении"
    RATING = "rating", "Рейтинг"
    CALENDAR = "calendar", "Календарь"
    ANTI_DOPING = "anti_doping", "Антидопинг"


class Document(models.Model):
    year = models.ForeignKey("core.Year", models.PROTECT, db_index=False, verbose_name="Год")
    type = models.TextField("Тип документа", choices=DocumentType)
    title = models.TextField("Заголовок")
    file_key = MediaFileField("Файл", upload_to=document_path, original_name="filename")
    filename = models.TextField("Имя файла", blank=True)

    class Meta:
        verbose_name = "документ"
        verbose_name_plural = "Документы"
        db_table = "document"
        indexes = [models.Index(fields=["year", "type"], name="document_year_type")]
        constraints = [
            models.CheckConstraint(condition=Q(type__in=DocumentType.values), name="document_type"),
            models.CheckConstraint(condition=~Q(file_key=""), name="document_key_present"),
        ]

    def clean(self):
        super().clean()
        if self.pk and self.type != DocumentType.REGULATION and self.calendar_entries.exists():
            raise ValidationError({"type": "Регламент используется в календаре. Сначала отвяжите его от соревнований."})

    def __str__(self):
        return self.title
