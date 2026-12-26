import json
import os
import platform
import re
import shutil
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import django
from django.conf import settings
from django.db import connection
from django.utils import timezone as tz


def _memory():
    """Память Linux с учётом кеша, который система может освободить."""
    try:
        values = {}
        for line in Path("/proc/meminfo").read_text().splitlines():
            if line.startswith(("MemTotal:", "MemAvailable:")):
                name, amount, unit = line.split()
                if unit != "kB":
                    return None
                values[name] = int(amount) * 1024
        total = values["MemTotal:"]
        available = values["MemAvailable:"]
    except (OSError, ValueError, KeyError):
        return None
    if total <= 0 or not 0 <= available <= total:
        return None
    used = total - available
    return {"total": total, "used": used, "percent": round(100 * used / total)}


def _cpu_times():
    with Path("/proc/stat").open() as stats:
        fields = stats.readline().split()
    if not fields or fields[0] != "cpu":
        raise ValueError("Нет суммарной статистики CPU")
    # guest и guest_nice уже включены в user и nice.
    user, nice, system, idle, wait, irq, softirq, steal = map(int, fields[1:9])
    busy = user + nice + system + irq + softirq + steal
    return busy, busy + idle + wait


def _cpu_percent():
    """Доля занятого времени по всем логическим процессорам за короткий интервал."""
    try:
        busy, total = _cpu_times()
        time.sleep(0.2)
        new_busy, new_total = _cpu_times()
    except (OSError, ValueError):
        return None
    elapsed = new_total - total
    active = new_busy - busy
    if elapsed <= 0 or not 0 <= active <= elapsed:
        return None
    return round(100 * active / elapsed)


def server_status():
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT current_setting('server_version'), pg_database_size(current_database()),
                   pg_postmaster_start_time()
        """)
        pg_version, pg_bytes, pg_started = cursor.fetchone()
    disk = shutil.disk_usage(settings.BASE_DIR)
    cpu_percent = _cpu_percent()
    return {
        "checked": tz.now(), "system": platform.system(), "machine": platform.machine(),
        "cpu_count": os.cpu_count(), "cpu_percent": cpu_percent,
        "python_version": platform.python_version(),
        "django_version": django.get_version(), "pg_version": pg_version.split()[0],
        "pg_bytes": pg_bytes, "pg_started": pg_started, "disk": disk,
        "memory": _memory(),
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
