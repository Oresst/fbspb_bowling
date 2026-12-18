from django import forms
from django.contrib import admin

from apps.core.admin import FederationAdmin
from .models import Athlete, Rating


@admin.register(Athlete)
class AthleteAdmin(FederationAdmin):
    list_display = ("name", "gender", "grade")
    search_fields = ("name",)
    list_filter = ("gender", "grade")
    ordering = ("name", "id")
    fields = ("name", "gender", "grade")


class RatingForm(forms.ModelForm):
    def clean(self):
        data = super().clean()
        event, year = data.get("tournament"), data.get("year")
        if event and year and event.year_id != year.pk:
            self.add_error("year", "Выберите год этого турнира.")
        return data


@admin.register(Rating)
class RatingAdmin(FederationAdmin):
    form = RatingForm
    list_display = ("sportsman", "points", "tournament", "year")
    autocomplete_fields = ("sportsman", "tournament")
    list_filter = ("year",)
    list_select_related = ("sportsman", "year", "tournament")
    search_fields = ("sportsman__name", "tournament__name")
    ordering = ("-year__year", "-points")
