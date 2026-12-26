"""Публикует метаданные завершённых дампов в отдельном каталоге для панели."""
import argparse
import json
import os
import stat
import tempfile
from datetime import datetime, timezone
from pathlib import Path


def publish(root, *, local=False):
    archives = root / "backups"
    if local:
        archives.mkdir(mode=0o700, exist_ok=True)
    directory = archives / "index" if local else root / "backup-index"
    if directory.is_symlink() or archives.is_symlink():
        raise ValueError("Для списка копий и архивов нужны обычные каталоги")
    entries = []
    for path in archives.iterdir():
        try:
            day = datetime.strptime(path.name, "fbspb-%Y-%m-%d.dump")
        except ValueError:
            continue
        if day.strftime("fbspb-%Y-%m-%d.dump") != path.name:
            continue
        info = path.lstat()
        if stat.S_ISREG(info.st_mode) and info.st_size:
            entries.append({"name": path.name, "size": info.st_size, "mtime": int(info.st_mtime)})

    directory.mkdir(exist_ok=True)
    # backup.sh запускается с umask 077. Веб-процессу нужны только права на чтение списка.
    directory.chmod(0o755)
    with tempfile.NamedTemporaryFile(mode="w", dir=directory, delete=False) as stream:
        json.dump({"updated": int(datetime.now(timezone.utc).timestamp()), "files": entries}, stream)
        os.fchmod(stream.fileno(), 0o644)
    os.replace(stream.name, directory / "index.json")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--local", action="store_true", help="Использовать папку backups в корне проекта")
    args = parser.parse_args()
    project = Path(__file__).resolve().parent.parent
    publish(project if args.local else project.parent, local=args.local)
