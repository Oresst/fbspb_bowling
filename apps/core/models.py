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


class HolidaySettings(models.Model):
    class Theme(models.IntegerChoices):
        NEW_YEAR = 1, "Новый год"

    theme = models.PositiveSmallIntegerField("Праздник", primary_key=True, choices=Theme.choices)
    enabled = models.BooleanField("Тема включена", default=False)

    class Meta:
        db_table = "holiday_settings"
        verbose_name = verbose_name_plural = "Праздничное оформление"

    @classmethod
    def for_theme(cls, theme):
        return cls.objects.filter(pk=theme).first() or cls(theme=theme)
