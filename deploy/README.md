# Сервер ФБСПБ

Исходники находятся в /opt/fbspb/app, режим в /opt/fbspb/environment. Запускайте команды из каталога приложения. Скрипт deploy/compose задаёт имя проекта fbspb и подключает docker-compose.yml и docker-compose.prod.yml. Для режима staging он добавляет docker-compose.staging.yml. Обычная команда docker compose без этих параметров запускает локальную конфигурацию с другими томами.

## Первый запуск

На существующем сервере уже работают системный Nginx и автоматическое продление сертификата через snap.certbot.renew.timer. Внешние HTTP и HTTPS обрабатывает системный Nginx. Он проксирует HTTPS на контейнер Nginx через 127.0.0.1:18080. Оставьте этот адрес закрытым извне. В production контейнер передаёт Django фиксированную схему https. Адрес клиента для ограничения запросов передаёт системный Nginx. Внутри сети Docker работает Uvicorn с одним воркером. PostgreSQL и MinIO не публикуют порты.

На новом сервере подготовьте сертификат для фбспб.рф и каталог /opt/fbspb/app с исходниками. Образ MinIO собирайте на машине с достаточным объёмом памяти под архитектуру сервера и переносите через docker save и docker load. Нужный тег указан в docker-compose.yml. На сервере с 1 ГБ памяти сборка Go может исчерпать память.

```sh
cd /opt/fbspb/app
umask 077
echo production > ../environment
python3 init_env.py
grep -q '^DOMAIN=' .env || echo 'DOMAIN=xn--90aa5bhn.xn--p1ai' >> .env
deploy/compose config -q
deploy/compose up -d --no-build db minio minio-init
deploy/release.sh
deploy/compose exec web python manage.py createsuperuser
install -m 0644 deploy/cron /etc/cron.d/fbspb-redesign
deploy/backup.sh
```

Для действующего домена установите deploy/site.conf в конфигурацию системного Nginx после проверки внутреннего порта. Сохраните предыдущую конфигурацию перед заменой. Проверьте `nginx -t`, затем выполните `systemctl reload nginx`. Проверяйте продление через `systemctl list-timers snap.certbot.renew.timer`. HSTS включён для основного домена. Поддомены и preload требуют отдельного решения о поддержке HTTPS на всех поддоменах.

## Обновление

Обновите файлы приложения, сохраняя серверный .env и каталог /opt/fbspb/backups. Не переносите локальные секреты. Для обновления выполните

```sh
cd /opt/fbspb/app
deploy/release.sh
deploy/compose ps
deploy/compose logs --tail 50 web nginx
```

Скрипт собирает образ с меткой времени, запускает тесты с отдельной тестовой БД и проверяет Django. После миграций и collectstatic он проверяет доступность главной, статики и админки. Тег релиза передаётся в SITE_VERSION. При ошибке запуска скрипт пытается вернуть предыдущий образ web. Для ручного возврата выполните `deploy/release.sh rollback`. Эта команда доступна после второго успешного релиза. Версия хранится в ../current, предыдущая в ../previous. Откат приложения не меняет БД, конфигурацию Nginx или MinIO. Для несовместимых миграций подготовьте план восстановления до обновления.

## Очистка образов приложения

После двух успешных релизов можно проверить список старых образов без удаления. Запускайте команды из `/opt/fbspb/app`.

```sh
deploy/release.sh cleanup
```

Для разовой очистки выполните `deploy/release.sh cleanup --apply`. Скрипт заново проверит список и удалит только теги `fbspb-web` из 14 цифр, кроме версий из `../current` и `../previous`. Он пропустит образы, которые используют работающие или остановленные контейнеры. Если не удалось подтвердить обе версии, очистка остановится. Тома, другие репозитории и кеш сборки сохраняются.

Чтобы включить автоматическую очистку после успешных релизов, один раз создайте файл на сервере.

```sh
touch /opt/fbspb/auto-cleanup
```

Для отключения удалите этот файл командой `rm /opt/fbspb/auto-cleanup`. По умолчанию автоочистка выключена. При откате или неудачном релизе она пропускается. Ошибка очистки выводит предупреждение и сохраняет успешно запущенный релиз.

## Бэкап PostgreSQL

Задание /etc/cron.d/fbspb-redesign выполняется в 03:00 по Москве и после перезагрузки. deploy/backup.sh оставляет один архив в сутки в закрытом каталоге /opt/fbspb/backups. Хранятся текущий день и шесть предыдущих. Перед публикацией архива скрипт проверяет чтение через pg_restore. Файлы MinIO в архив не входят. Копии хранятся на том же сервере, поэтому при потере диска будут потеряны и они.

Проверка восстановления в отдельной БД с уникальным именем

```sh
set -e
cd /opt/fbspb/app
archive=$(ls -t ../backups/fbspb-*.dump | head -1)
test -s "$archive"
check_db="restore_check_$$"
deploy/compose exec -T db createdb -U fbspb "$check_db"
deploy/compose exec -T db pg_restore -U fbspb --exit-on-error -d "$check_db" < "$archive"
deploy/compose exec -T db psql -U fbspb -d "$check_db" -c 'SELECT count(*) FROM bowling.game'
deploy/compose exec -T db dropdb -U fbspb "$check_db"
```

## Память

В docker-compose.prod.yml ограничены четыре постоянно работающих контейнера. Для web лимит составляет 288 МиБ, для db 256 МиБ, для minio 224 МиБ, для nginx 48 МиБ. В сумме это 816 МиБ. Лимиты не резервируют память. Одноразовые задачи сборки, тестирования и инициализации могут дополнительно использовать память хоста. На текущем сервере ядро поддерживает лимиты RAM без отдельного контроля swap.

Для PostgreSQL заданы shared_buffers=64MB, work_mem=2MB, maintenance_work_mem=32MB и max_connections=25. В MinIO сохранён GOMEMLIMIT=192MiB. После изменения параметров БД нужен перезапуск контейнера db. Проверяйте потребление через `docker stats --no-stream` и состояние сервисов через `deploy/compose ps`.
