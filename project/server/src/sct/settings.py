"""Process settings read from the environment (secrets come from .env)."""
import os


def database_url() -> str:
    return os.environ.get("DATABASE_URL", "postgresql://sct:sct@localhost:5432/sct")


def heartbeat_dir() -> str:
    return os.environ.get("HEARTBEAT_DIR", "/tmp")


def data_dir():
    from pathlib import Path
    return Path(os.environ.get("DATA_DIR", "/data"))
