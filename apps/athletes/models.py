from django.db import models
from django.db.models import Q

from apps.core.storage import MediaFileField


class Athlete(models.Model):
    class Gender(models.TextChoices):
        MALE = "male", "Мужской"
        FEMALE = "female", "Женский"

    name = models.TextField()
    gender = models.TextField(choices=Gender)
    grade = models.TextField(null=True, blank=True)
    photo_key = MediaFileField(upload_to="athletes/", null=True, blank=True)

    class Meta:
        db_table = "athlete"
        constraints = [
            models.CheckConstraint(condition=Q(gender__in=["male", "female"]), name="athlete_gender"),
        ]

    def __str__(self):
        return self.name


class Rating(models.Model):
    year = models.ForeignKey("core.Year", models.PROTECT, db_index=False)
    tournament = models.ForeignKey("tournaments.Tournament", models.PROTECT, db_constraint=False)
    sportsman = models.ForeignKey(Athlete, models.PROTECT, related_name="ratings")
    points = models.DecimalField(max_digits=10, decimal_places=2)

    class Meta:
        db_table = "rating"
        indexes = [models.Index(fields=["year", "sportsman"], name="rating_year")]
        constraints = [
            models.UniqueConstraint(fields=["tournament", "sportsman"], name="rating_per_athlete"),
        ]
