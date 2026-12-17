from django.db import models


class Year(models.Model):
    year = models.IntegerField("Год", unique=True)

    class Meta:
        verbose_name = "год"
        verbose_name_plural = "Годы"
        db_table = "years"
        ordering = ["-year"]

    def __str__(self):
        return str(self.year)
