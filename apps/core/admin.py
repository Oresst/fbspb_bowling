from django.contrib import admin
from django.contrib.admin.widgets import AdminTextInputWidget
from django.db import models
from django.utils.html import format_html

from .models import Year

admin.site.site_header = "Федерация боулинга Санкт-Петербурга"
admin.site.site_title = "ФБСПБ"
admin.site.index_title = "Управление сайтом"
admin.site.empty_value_display = "—"


class FederationAdmin(admin.ModelAdmin):
    list_per_page = 30
    formfield_overrides = {models.TextField: {"widget": AdminTextInputWidget}}

    def formfield_for_dbfield(self, db_field, request, **kwargs):
        if isinstance(db_field, models.TextField) and db_field.null and not db_field.choices:
            kwargs["empty_value"] = None
        return super().formfield_for_dbfield(db_field, request, **kwargs)


def thumbnail(file):
    if file:
        return format_html(
            '<a href="{}"><img src="{}" alt="Просмотр" width="56" height="48" '
            'loading="lazy" style="object-fit:cover;border-radius:5px"></a>',
            file.url, file.url,
        )


@admin.register(Year)
class YearAdmin(FederationAdmin):
    list_display = ("year",)
    search_fields = ("=year",)
