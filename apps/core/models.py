from django.db import models


class Year(models.Model):
    year = models.IntegerField(unique=True)

    class Meta:
        db_table = "years"
        ordering = ["-year"]

    def __str__(self):
        return str(self.year)
