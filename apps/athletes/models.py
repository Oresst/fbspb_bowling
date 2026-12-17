from django.db import models
from django.db.models import Q

from apps.core.storage import MediaFileField


class Athlete(models.Model):
    class Gender(models.TextChoices):
        MALE = "male", "Мужской"
        FEMALE = "female", "Женский"

    name = models.TextField("Фамилия и имя")
    gender = models.TextField("Пол", choices=Gender)
    grade = models.TextField("Разряд", null=True, blank=True)
    photo_key = MediaFileField("Фотография", upload_to="athletes/", null=True, blank=True)

    class Meta:
        verbose_name = "спортсмен"
        verbose_name_plural = "Спортсмены"
        db_table = "athlete"
        constraints = [
            models.CheckConstraint(condition=Q(gender__in=["male", "female"]), name="athlete_gender"),
        ]

    def __str__(self):
        return self.name


class Rating(models.Model):
    year = models.ForeignKey("core.Year", models.PROTECT, db_index=False, verbose_name="Год")
    tournament = models.ForeignKey("tournaments.Tournament", models.PROTECT, db_constraint=False, verbose_name="Турнир")
    sportsman = models.ForeignKey(Athlete, models.PROTECT, related_name="ratings", verbose_name="Спортсмен")
    points = models.DecimalField("Очки", max_digits=10, decimal_places=2)

    class Meta:
        verbose_name = "начисление рейтинга"
        verbose_name_plural = "Рейтинг"
        db_table = "rating"
        indexes = [models.Index(fields=["year", "sportsman"], name="rating_year")]
        constraints = [
            models.UniqueConstraint(fields=["tournament", "sportsman"], name="rating_per_athlete"),
        ]

    def __str__(self):
        return f"{self.sportsman} · {self.tournament} · {self.points}"
