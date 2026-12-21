"""Add missing Compose secrets without rotating existing credentials."""
from pathlib import Path
from secrets import token_hex


def init_env(path):
    path.touch(mode=0o600, exist_ok=True)
    content = path.read_text(encoding="utf-8")
    keys = {line.partition("=")[0].strip().replace("export ", "", 1)
            for line in content.splitlines() if "=" in line}
    sizes = {"FBSPB_DB_PASSWORD": 32, "DJANGO_SECRET_KEY": 48, "MINIO_ROOT_PASSWORD": 32,
             "MINIO_APP_PASSWORD": 32, "CALENDAR_API_TOKEN": 32, "RESULTS_API_TOKEN": 32}
    missing = [f"{key}={token_hex(size)}\n" for key, size in sizes.items() if key not in keys]
    if missing:
        with path.open("a", encoding="utf-8") as stream:
            if content and not content.endswith("\n"):
                stream.write("\n")
            stream.writelines(missing)


if __name__ == "__main__":
    init_env(Path(__file__).with_name(".env"))
