import logging

from django.db import transaction
from django.db.models.signals import post_save, pre_delete, pre_save

from apps.documents.models import Document
from apps.news.models import News
from apps.tournaments.models import Tournament


logger = logging.getLogger(__name__)

# Все три поля используют общий бакет и могут ссылаться на один ключ.
MEDIA_FIELDS = {
    Document: "file_key",
    Tournament: "pdf_key",
    News: "cover_key",
}


def stored_key(sender, instance, using):
    """Берёт ключ из БД, даже если объект в памяти уже изменён."""
    rows = sender.objects.using(using).filter(pk=instance.pk)
    if transaction.get_connection(using).in_atomic_block:
        rows = rows.select_for_update()
    return rows.values_list(MEDIA_FIELDS[sender], flat=True).first()


def schedule_cleanup(sender, key, using):
    """После фиксации транзакции удаляет только файл без оставшихся ссылок."""
    if not key:
        return

    def delete_if_unused():
        try:
            for model, name in MEDIA_FIELDS.items():
                if model.objects.using(using).filter(**{name: key}).exists():
                    return
            sender._meta.get_field(MEDIA_FIELDS[sender]).storage.delete(key)
        except Exception:
            # Изменения уже сохранены. Ошибка хранилища не должна прерывать другие удаления.
            logger.exception("Не удалось очистить медиафайл %s", key)

    transaction.on_commit(delete_if_unused, using=using)


def remember_file(sender, instance, using, raw, update_fields, **kwargs):
    """Запоминает предыдущий ключ до загрузки нового файла."""
    instance._previous_media_key = None
    if raw or instance.pk is None:
        return
    if update_fields is not None and MEDIA_FIELDS[sender] not in update_fields:
        return
    instance._previous_media_key = stored_key(sender, instance, using)


def cleanup_replaced_file(sender, instance, using, raw, **kwargs):
    """Обрабатывает замену файла и флажок очистки в админке."""
    previous = instance.__dict__.pop("_previous_media_key", None)
    if not raw and previous and previous != getattr(instance, MEDIA_FIELDS[sender]).name:
        schedule_cleanup(sender, previous, using)


def cleanup_deleted_file(sender, instance, using, **kwargs):
    """Django вызывает pre_delete внутри транзакции и при массовом удалении."""
    schedule_cleanup(sender, stored_key(sender, instance, using), using)


def connect_media_cleanup():
    for model in MEDIA_FIELDS:
        pre_save.connect(remember_file, sender=model)
        post_save.connect(cleanup_replaced_file, sender=model)
        pre_delete.connect(cleanup_deleted_file, sender=model)
