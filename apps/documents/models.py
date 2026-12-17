from django.db import models
from django.db.models import Q

from apps.core.storage import MediaFileField


class Document(models.Model):
    year = models.ForeignKey("core.Year", models.PROTECT, db_index=False)
    type = models.TextField()
    title = models.TextField()
    file_key = MediaFileField(upload_to="documents/", original_name="filename")
    filename = models.TextField(blank=True)

    class Meta:
        db_table = "document"
        indexes = [models.Index(fields=["year", "type"], name="document_year_type")]
        constraints = [
            models.CheckConstraint(condition=Q(type__regex="^[a-z][a-z0-9_]*$"), name="document_type"),
            models.CheckConstraint(condition=~Q(file_key=""), name="document_key_present"),
        ]

    def __str__(self):
        return self.title
