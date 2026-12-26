import json
import os
import platform
import re
import shutil
from datetime import datetime, timedelta, timezone
from pathlib import Path

import django
from django.conf import settings
from django.db import connection
from django.utils import timezone as tz


def _memory():
    """Данные контейнера в cgroup v2, без доступа к Docker API."""
    try:
        root = Path("/sys/fs/cgroup")
        used = int((root / "memory.current").read_text())
        limit = (root / "memory.max").read_text().strip()
        return used, None if limit == "max" else int(limit)
    except (OSError, ValueError):
        return None, None


def server_status():
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT current_setting('server_version'), pg_database_size(current_database()),
                   pg_postmaster_start_time()
        """)
        pg_version, pg_bytes, pg_started = cursor.fetchone()
    disk = shutil.disk_usage(settings.BASE_DIR)
    used, limit = _memory()
    return {
        "checked": tz.now(), "system": platform.system(), "machine": platform.machine(),
        "cpu": os.cpu_count(), "python_version": platform.python_version(),
        "django_version": django.get_version(), "pg_version": pg_version.split()[0],
        "pg_bytes": pg_bytes, "pg_started": pg_started, "disk": disk,
        "memory_used": used, "memory_limit": limit,
    }


def backup_status():
    # Ни имена файлов, ни пути из запроса не используются для чтения с диска.
    try:
        data = json.loads(settings.BACKUP_INDEX.read_text(encoding="utf-8"))
        updated = datetime.fromtimestamp(data["updated"], timezone.utc)
        backups = []
        for entry in data["files"]:
            if not re.fullmatch(r"fbspb-\d{4}-\d{2}-\d{2}\.dump", entry["name"]):
                raise ValueError
            if not isinstance(entry["size"], int) or entry["size"] <= 0:
                raise ValueError
            backups.append({
                "name": entry["name"], "size": entry["size"],
                "created": datetime.fromtimestamp(entry["mtime"], timezone.utc),
            })
    except FileNotFoundError:
        return {"index_missing": True}
    except (OSError, ValueError, KeyError, TypeError, OverflowError):
        return {"index_error": True}
    backups.sort(key=lambda item: item["created"], reverse=True)
    return {
        "backups": backups, "updated": updated,
        "total_bytes": sum(item["size"] for item in backups),
        "stale": bool(backups and tz.now() - backups[0]["created"] > timedelta(hours=26)),
    }
