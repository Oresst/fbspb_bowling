from django.contrib import admin
from django.contrib.admin.widgets import AdminTextareaWidget

from apps.core.admin import FederationAdmin, thumbnail
from .models import News


@admin.register(News)
class NewsAdmin(FederationAdmin):
    list_display = ("title", "image", "tournament", "published_at", "views_count")
    list_filter = ("published_at", ("tournament", admin.EmptyFieldListFilter))
    list_select_related = ("tournament",)
    search_fields = ("title", "short_description", "description", "tournament__name")
    ordering = ("-published_at", "-id")
    autocomplete_fields = ("tournament",)
    readonly_fields = ("views_count", "image")
    fields = ("title", "short_description", "description", "cover_key", "image",
              "tournament", "published_at", "views_count")

    def formfield_for_dbfield(self, db_field, request, **kwargs):
        if db_field.name == "tournament":
            kwargs["help_text"] = "Для информационной новости оставьте поле пустым."
        if db_field.name == "description":
            kwargs["help_text"] = (
                "В информационной новости начинайте каждый абзац с новой строки. "
                "Для подзаголовка используйте «## », для списка — «1. », «2. » или «- ». "
                "Ссылки и адреса электронной почты станут кликабельными."
            )
        if db_field.name in ("short_description", "description"):
            rows = 3 if db_field.name == "short_description" else 14
            kwargs["widget"] = AdminTextareaWidget(attrs={"rows": rows})
        return super().formfield_for_dbfield(db_field, request, **kwargs)

    @admin.display(description="Превью")
    def image(self, obj):
        return thumbnail(obj.cover_key)
