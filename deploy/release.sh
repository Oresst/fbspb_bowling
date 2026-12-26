#!/bin/sh
# Обновление приложения и откат на предыдущий образ с совместимой схемой БД.
set -eu
cd "$(dirname "$0")/.."
exec 8>../release.lock
flock -n 8 || exit 1

is_release_tag() {
    case "$1" in *[!0-9]*) return 1 ;; esac
    [ "${#1}" -eq 14 ]
}

cleanup_images() {
    current_tag=$(cat ../current) || return 1
    previous_tag=$(cat ../previous) || return 1
    if ! is_release_tag "$current_tag" || ! is_release_tag "$previous_tag" || [ "$current_tag" = "$previous_tag" ]; then
        echo "Invalid release tags in current or previous" >&2
        return 1
    fi
    docker image inspect "fbspb-web:$current_tag" "fbspb-web:$previous_tag" >/dev/null || return 1
    tags=$(docker image ls fbspb-web --format '{{.Tag}}') || return 1
    count=0
    for tag in $tags; do
        is_release_tag "$tag" || continue
        case "$tag" in "$current_tag"|"$previous_tag") continue ;; esac
        image="fbspb-web:$tag"
        containers=$(docker container ls -aq --filter "ancestor=$image") || return 1
        [ -z "$containers" ] || continue
        if [ "$1" = --apply ]; then
            docker image rm "$image" || return 1
        else
            echo "Would remove $image"
        fi
        count=$((count + 1))
    done
    if [ "$count" -eq 0 ]; then
        echo "No unused release images"
    fi
}

previous=$(cat ../current 2>/dev/null || true)
action=${1:-deploy}
case "$action" in
    cleanup)
        if [ "$#" -gt 2 ] || { [ "$#" -eq 2 ] && [ "$2" != --apply ]; }; then
            echo "Usage: $0 cleanup [--apply]" >&2
            exit 2
        fi
        cleanup_images "${2:-}"
        exit 0
        ;;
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
    *) echo "Usage: $0 [deploy|rollback|cleanup [--apply]]" >&2; exit 2 ;;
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

# При первом обновлении панель сразу увидит уже существующие резервные копии.
if [ "$action" = deploy ] && [ -r ../backups ]; then
    python3 deploy/backup_index.py || echo "Warning: backup index update failed" >&2
fi
if [ "$action" = deploy ] && [ -f ../auto-cleanup ] && [ -n "$previous" ]; then
    cleanup_images --apply || echo "Warning: image cleanup failed" >&2
fi
