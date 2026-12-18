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

## Docker Compose для разработки

Запустите Docker Desktop. В корне репозитория выполните

```sh
python3 init_env.py
docker compose up -d --build
docker compose ps
docker compose logs -f web
```

init_env.py добавляет в .env недостающие FBSPB_DB_PASSWORD, DJANGO_SECRET_KEY, MINIO_ROOT_PASSWORD и MINIO_APP_PASSWORD. Существующие значения сохраняются. Сохраните его вместе с локальной базой. Изменение пароля в .env после инициализации тома не меняет пароль в PostgreSQL.

Django ждёт готовности PostgreSQL 16, выполняет migrate и запускает сервер на http://127.0.0.1:8000/. Каталоги apps, config, templates и static подключены с компьютера. После изменения req.txt повторите сборку.

Проверка подключения из Django, запуск тестов и создание администратора

```sh
docker compose exec web python manage.py shell -c 'from django.db import connection; print(connection.ensure_connection() or connection.is_usable())'
docker compose exec web python manage.py test
docker compose exec web python manage.py createsuperuser
```

Команда `docker compose down` останавливает проект и сохраняет тома postgres_data и minio_data. Флаг -v удаляет данные.

### Хранилище медиа MinIO

Для запуска хранилища отдельно от приложения выполните

```sh
python3 init_env.py
docker compose build minio
docker compose up -d minio minio-init
docker compose ps -a
```

Если образ уже собран, достаточно команды `docker compose up -d --no-build minio minio-init`. Образ собирается из закреплённых версий исходников сервера и клиента mc. Оба сервиса используют один образ. После готовности сервера minio-init создаёт единый публичный бакет fbspb-media и завершается с кодом 0. Повторный запуск сохраняет содержимое бакета. Объекты хранятся в томе minio_data.

- S3 API с компьютера доступен по http://127.0.0.1:9000, внутри сети Compose по http://minio:9000.
- Консоль доступна по http://127.0.0.1:9001. Логин fbspb-admin, пароль из MINIO_ROOT_PASSWORD в .env.
- Для проверки выполните `docker compose run --rm --no-deps --entrypoint /mc minio-init ls storage/`.

При старте minio-init настраивает пользователя fbspb-django и его права. Пароль MINIO_APP_PASSWORD берётся из окружения или локального .env. После смены пароля повторно запустите minio-init и перезапустите Django. Административные данные MinIO в web не передаются.

Файлы хранятся под уникальными именами в публичном бакете. Поля Athlete.photo_key, News.cover_key, Tournament.pdf_key и Document.file_key используют соответственно префиксы athletes/, news/, tournaments/ и documents/. Для загрузки присвойте полю Django File и вызовите save() модели. Исходные имена протоколов и документов сохраняются автоматически. Свойство .url возвращает постоянную ссылку без подписи. С момента загрузки по прямой ссылке доступен любой файл, включая файлы черновиков. Анонимная запись, удаление и просмотр списка объектов запрещены. MINIO_ENDPOINT используется сервером, MINIO_PUBLIC_ENDPOINT задаёт адрес для браузера. По умолчанию для браузера используется http://127.0.0.1:9000.

Удаление записи или замена файла не удаляет старый объект автоматически. Для явного удаления используется метод .delete() поля файла. Для обязательного документа удаляйте объект отдельно от записи. Запустите `TEST_MINIO=1 python manage.py test` для проверки с локальным бакетом и тестовой БД. Тесты удаляют свои объекты.

### PostgreSQL и MinIO в Docker, Django на компьютере

Чтобы запускать Django из IDE или терминала на компьютере, остановите сервис web и используйте опубликованный порт 5433. Внутри Compose адрес базы равен db:5432.

```sh
docker compose stop web
python3 init_env.py
docker compose up -d db minio minio-init
source .venv/bin/activate
source .env
export DJANGO_SECRET_KEY
export PGHOST=127.0.0.1 PGPORT=5433 PGDATABASE=fbspb PGUSER=fbspb PGPASSWORD="$FBSPB_DB_PASSWORD"
python manage.py migrate
python manage.py runserver
```

## Локальный запуск без Docker

Создайте отдельную пустую базу PostgreSQL для разработки. По умолчанию используется fbspb на localhost, порт 5432, пользователь операционной системы. Для других параметров задайте PGDATABASE, PGHOST, PGPORT, PGUSER и PGPASSWORD в окружении терминала или конфигурации запуска IDE. Для PostgreSQL переменные из .env автоматически не загружаются.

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
- apps/core — общие страницы и главная. Главная получает календарь из PostgreSQL, /leadership/ работает без обращения к БД. Общие шапка и подвал находятся в templates/base.html.
- apps/news — публикации.
- apps/athletes — спортсмены, профили и рейтинг.
- apps/tournaments — соревнования, этапы и результаты.
- apps/documents — документы федерации.
- templates и static — общие шаблоны и статические ресурсы.
- staticfiles — результат collectstatic. Исключён из Git.

## Модели и база данных

Миграции Django создают отдельную схему bowling для 13 предметных таблиц. Служебные таблицы Django остаются в public. Для подключения используется search_path=bowling,public. Не запускайте schema.sql в базе Django.

- core содержит Year.
- athletes содержит Athlete (таблица athlete, полное имя в поле name) и Rating.
- tournaments содержит Tournament, Division, Member, Stage, StageResult, Game, PersonalResult и TeamRound.
- news и documents содержат News и Document.

Составные первичные ключи описаны через CompositePrimaryKey. Составные внешние ключи добавлены через RunSQL в миграциях athletes и tournaments. При изменении этих связей обновляйте также ограничения PostgreSQL. Поле roster_key вычисляется базой.

В pdf_key, file_key, photo_key и cover_key хранятся ключи объектов MinIO. Исходные имена документов и протоколов сохраняются отдельно. Функции и представления из api.sql не устанавливаются миграциями моделей.

## Администрирование

Панель доступна на http://127.0.0.1:8000/admin/. При первом развёртывании создайте пользователя командой `python manage.py createsuperuser`. Права сотрудников на просмотр, создание, изменение и удаление назначаются в разделе «Пользователи и группы».

1. Создайте год в справочнике, затем добавьте спортсменов.
2. Создайте турнир, сохраните его и откройте «Зачёты и результаты».
3. Задайте зачёты и этапы, затем добавьте участников. Код зачёта должен совпадать с кодом в турнире.
4. Заполняйте результаты этапов до связанных партий и командных туров. Для личного участия без команды оставьте номер результата и позицию пустыми.
5. Начисления рейтинга, новости и документы ведутся в отдельных разделах.

Для шести моделей с составным первичным ключом используются формы внутри турнира. Сотруднику нужен доступ к просмотру турнира и соответствующим моделям. Части первичного ключа нельзя менять при редактировании. Файлы из админки доступны по публичным ссылкам сразу после загрузки.

## Тестовый календарь

В локальном окружении после миграций выполните `python manage.py seed_calendar_2026`. Команда добавляет год 2026 и 16 опубликованных демонстрационных турниров с суффиксом «(тест)». При повторном запуске записи с теми же годом, названием и датой начала сохраняются без изменений. Даты и форматы не являются официальным расписанием.

На главной показываются опубликованные турниры текущего года по московскому времени. Данные обновляются при загрузке страницы. Для проверки турнира на границе месяцев выберите май и июнь 2026 года.
