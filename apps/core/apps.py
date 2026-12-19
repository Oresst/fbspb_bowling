from django.apps import AppConfig


class CoreConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.core'
    verbose_name = "Справочники"

    def ready(self):
        from .media_cleanup import connect_media_cleanup

        connect_media_cleanup()
