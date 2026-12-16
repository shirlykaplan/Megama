import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
ASSETS_DIR = BASE_DIR / "assets"


def _load_env_file():
    env_file = BASE_DIR / ".env"
    if not env_file.exists():
        return
    for line in env_file.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


_load_env_file()

CHUNK_SIZE = 4096
MAX_MESSAGE_SIZE = 1_000_000
IP = "127.0.0.1"
PORT = 5050

AES_KEY_HEX = os.environ.get(
    "STUDYFLOW_AES_KEY",
    "6eff9d3d37b52f9eae08f1af99949fe49ac327781aa16caf991bdb1c39e25975",
)

DB_CONFIG = {
    "host": os.environ.get("STUDYFLOW_DB_HOST", "localhost"),
    "user": os.environ.get("STUDYFLOW_DB_USER", "root"),
    "password": os.environ.get("STUDYFLOW_DB_PASSWORD", ""),
    "database": os.environ.get("STUDYFLOW_DB_NAME", "studyflow"),
}

LEGACY_DB_NAME = "mysql"

DDOS_WINDOW_SECONDS = 10
DDOS_SUSPECT_AFTER = 100
DDOS_BLOCK_AFTER = 300
DDOS_BLOCK_SECONDS = 60
