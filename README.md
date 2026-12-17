# Федерация боулинга Санкт-Петербурга

Django 5.2, Python 3.11, PostgreSQL. Команды выполняются из папки fbspb_redesign.

## Подготовка и проверка без базы

Если окружение ещё не создано, выполните `python3.11 -m venv .venv`.

```sh
source .venv/bin/activate
python -m pip install -r req.txt
python manage.py check
python manage.py test
```

## Локальный запуск

Создайте отдельную пустую базу PostgreSQL для разработки. По умолчанию используется fbspb на localhost, порт 5432, пользователь операционной системы. Для других параметров задайте PGDATABASE, PGHOST, PGPORT, PGUSER и PGPASSWORD в окружении терминала или конфигурации запуска IDE. Файл .env автоматически не читается.

Для постоянного ключа на время работы в терминале выполните первую команду один раз. Без ключа Django в режиме разработки создаёт новый ключ при каждом запуске процесса.

```sh
export DJANGO_SECRET_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(50))')"
python manage.py migrate
python manage.py runserver
```

Главная доступна по адресу http://127.0.0.1:8000/, административная панель по /admin/. Для входа создайте пользователя командой `python manage.py createsuperuser`.

По умолчанию включён режим разработки. Для отключения задайте DJANGO_DEBUG=0, постоянный DJANGO_SECRET_KEY и DJANGO_ALLOWED_HOSTS со списком хостов через запятую.

## Структура

- config — настройки, маршруты, ASGI и WSGI.
- apps/core — общие страницы и временная главная.
- apps/news — публикации.
- apps/athletes — спортсмены, профили и рейтинг.
- apps/tournaments — соревнования, этапы и результаты.
- apps/documents — документы федерации.
- templates и static — общие шаблоны и статические ресурсы.
- media и staticfiles — загруженные файлы и результат collectstatic. Исключены из Git.

Предметные модели ещё не реализованы. Миграции пока создают только служебные таблицы Django. Исходную SQL-схему из соседней папки tournament-api вручную применять к этой базе не нужно.
