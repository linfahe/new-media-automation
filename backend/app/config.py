"""Application configuration loaded from the repository-root .env file."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


REPOSITORY_ROOT = Path(__file__).resolve().parents[2]


def _path_from_env(value: str) -> Path:
    path = Path(value).expanduser()
    return path if path.is_absolute() else REPOSITORY_ROOT / path


def _load_env_files() -> None:
    env_file = os.getenv("ENV_FILE")
    if env_file:
        load_dotenv(_path_from_env(env_file), override=False)
    else:
        load_dotenv(REPOSITORY_ROOT / ".env", override=False)
    load_dotenv(REPOSITORY_ROOT / ".env.example", override=False)


_load_env_files()


@dataclass(frozen=True)
class Settings:
    app_env: str = os.getenv("APP_ENV", "development")
    app_host: str = os.getenv("APP_HOST", "127.0.0.1")
    app_port: int = int(os.getenv("APP_PORT", "8000"))
    frontend_origin: str = os.getenv("FRONTEND_ORIGIN", "http://localhost:5173")
    database_path: Path = _path_from_env(
        os.getenv("DATABASE_PATH", "backend/data/content_manager.db")
    )
    admin_email: str = os.getenv("ADMIN_EMAIL", "admin@example.com")
    admin_password: str = os.getenv("ADMIN_PASSWORD", "admin1234")
    admin_name: str = os.getenv("ADMIN_NAME", "内容管理员")
    session_ttl_hours: int = int(os.getenv("SESSION_TTL_HOURS", "24"))


settings = Settings()
