#!/bin/sh
# Обновление приложения и откат на предыдущий образ с совместимой схемой БД.
set -eu
cd "$(dirname "$0")/.."
exec 8>../release.lock
flock -n 8 || exit 1
previous=$(cat ../current 2>/dev/null || true)
action=${1:-deploy}
case "$action" in
    deploy)
        RELEASE=$(date -u +%Y%m%d%H%M%S)
        export RELEASE
        deploy/compose build web
        deploy/compose run --no-deps --rm -T -e DJANGO_HTTPS=0 -e DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1 web python manage.py test --noinput
        if [ "$(cat ../environment)" = production ]; then
            deploy/compose run --no-deps --rm -T web python manage.py check --deploy --fail-level ERROR
        fi
        ;;
    rollback)
        RELEASE=$(cat ../previous)
        export RELEASE
        docker image inspect "fbspb-web:$RELEASE" >/dev/null
        ;;
    *) echo "Usage: $0 [deploy|rollback]" >&2; exit 2 ;;
esac
activate() {
    deploy/compose up -d --wait --wait-timeout 120 --no-build --no-deps web || return 1
    deploy/compose up -d --no-build --no-deps --force-recreate nginx || return 1
    deploy/compose exec -T nginx nginx -t || return 1
    host=localhost
    if [ "$(cat ../environment)" = production ]; then
        host=$(deploy/compose exec -T web printenv DJANGO_ALLOWED_HOSTS) || return 1
    fi
    for path in / /static/admin/css/base.css /admin/login/; do
        code=$(curl --max-time 15 --retry 3 --retry-connrefused -sS -H "Host: $host" -o /dev/null -w '%{http_code}' "http://127.0.0.1:18080$path") || return 1
        [ "$code" = 200 ] || return 1
    done
}
if ! activate; then
    if [ -n "$previous" ]; then
        RELEASE=$previous
        activate
    fi
    exit 1
fi
if [ -n "$previous" ]; then
    echo "$previous" >../previous
fi
echo "$RELEASE" >../current
echo "Active release $RELEASE"
