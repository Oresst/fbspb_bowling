from django.contrib import admin
from django.utils.html import format_html

from apps.core.admin import FederationAdmin
from .models import Document


@admin.register(Document)
class DocumentAdmin(FederationAdmin):
    list_display = ("title", "year", "type", "download")
    fields = ("year", "type", "title", "file_key", "filename")
    readonly_fields = ("filename",)
    search_fields = ("title", "filename", "type")
    list_filter = ("year", "type")
    ordering = ("-year__year", "title")
    list_select_related = ("year",)

    @admin.display(description="Файл")
    def download(self, obj):
        if obj.file_key:
            return format_html('<a href="{}">{}</a>', obj.file_key.url, obj.filename)
