#!/bin/sh
set -eu

python manage.py migrate --noinput
python manage.py collectstatic --noinput
exec uvicorn config.asgi:application --host 0.0.0.0 --port 8000 --workers 1 --no-proxy-headers --lifespan off
