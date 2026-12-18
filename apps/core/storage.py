from pathlib import PurePosixPath
from uuid import uuid4

from django.core.exceptions import ImproperlyConfigured
from django.core.files.storage import storages
from django.db import models
from django.db.models.fields.files import FieldFile
from django.utils import timezone
from storages.backends.s3 import S3Storage


def document_path(instance, filename):
    return f"{instance.year.year}/{instance.type}/{filename}"


def protocol_path(instance, filename):
    return f"{instance.year.year}/protocols/{filename}"


def news_cover_path(instance, filename):
    return f"{timezone.localdate().year}/news/{filename}"


class PublicMediaStorage(S3Storage):
    def __init__(self, **options):
        if not options.get("secret_key"):
            raise ImproperlyConfigured("Задайте MINIO_APP_PASSWORD через init_env.py")
        super().__init__(**options)

    def url(self, name, parameters=None, expire=None, http_method=None):
        # The browser cannot resolve the Compose hostname. Use the public endpoint.
        return storages["media_urls"].url(name, parameters, expire, http_method)


class MediaFileField(models.FileField):
    """Keep the existing text keys and SQL NULL for absent optional files."""

    def __init__(self, *args, original_name=None, **kwargs):
        self.original_name = original_name
        kwargs.setdefault("max_length", 1024)
        super().__init__(*args, **kwargs)

    def deconstruct(self):
        name, path, args, kwargs = super().deconstruct()
        if self.original_name:
            kwargs["original_name"] = self.original_name
        return name, path, args, kwargs

    def db_type(self, connection):
        return models.TextField().db_type(connection)

    def generate_filename(self, instance, filename):
        path = PurePosixPath(filename.replace("\\", "/"))
        if self.original_name:
            setattr(instance, self.original_name, path.name)
        return super().generate_filename(instance, uuid4().hex + path.suffix.lower())

    def get_prep_value(self, value):
        if self.null and isinstance(value, FieldFile) and not value:
            return None
        return super().get_prep_value(value)

    def clean(self, value, model_instance):
        file = super().clean(value, model_instance)
        if self.original_name and file and not file._committed:
            setattr(model_instance, self.original_name, PurePosixPath(file.name).name)
        return file

    def pre_save(self, model_instance, add):
        file = super().pre_save(model_instance, add)
        if self.null and not file:
            if self.original_name:
                setattr(model_instance, self.original_name, None)
            return None
        return file
