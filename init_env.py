"""Create local Compose secrets once, preserving any existing .env."""
from pathlib import Path
from secrets import token_hex

if __name__ == "__main__":
    path = Path(__file__).with_name(".env")
    try:
        path.touch(mode=0o600, exist_ok=False)
    except FileExistsError:
        print("Существующий .env сохранён.")
    else:
        path.write_text(
            f"FBSPB_DB_PASSWORD={token_hex(32)}\n"
            f"DJANGO_SECRET_KEY={token_hex(48)}\n",
            encoding="utf-8",
        )
