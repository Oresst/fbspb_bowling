#!/bin/sh
# Один архив за календарный день по московскому времени.
set -eu
umask 077
cd "$(dirname "$0")/.."
export TZ=Europe/Moscow
dir=../backups
mkdir -p "$dir"
chmod 700 "$dir"
exec 9>"$dir/.lock"
flock -n 9 || exit 1
today=$(date +%F)
cutoff=$(date -d "$today -6 days" +%F)
for file in "$dir"/fbspb-????-??-??.dump; do
    [ -f "$file" ] || continue
    if [ "$file" '<' "$dir/fbspb-$cutoff.dump" ]; then
        rm -- "$file"
    fi
done
archive="$dir/fbspb-$today.dump"
tmp="$dir/.fbspb.partial"
rm -f "$tmp"
if [ ! -s "$archive" ]; then
    trap 'rm -f "$tmp"' EXIT
    trap 'exit 1' HUP INT TERM
    deploy/compose exec -T db pg_dump -U fbspb -d fbspb -Fc > "$tmp"
    deploy/compose exec -T db pg_restore --exit-on-error --file=/dev/null < "$tmp"
    mv "$tmp" "$archive"
    echo "Saved $archive"
fi
python3 deploy/backup_index.py
