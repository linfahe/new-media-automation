"""Application configuration loaded from the repository-root .env file."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlparse

from dotenv import load_dotenv


REPOSITORY_ROOT = Path(__file__).resolve().parents[2]


def _path_from_env(value: str) -> Path:
    path = Path(value).expanduser()
    return path if path.is_absolute() else REPOSITORY_ROOT / path


def _bool_from_env(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _load_env_files() -> None:
    env_file = os.getenv("ENV_FILE")
    if env_file:
        load_dotenv(_path_from_env(env_file), override=False)
    else:
        load_dotenv(REPOSITORY_ROOT / ".env", override=False)
    load_dotenv(REPOSITORY_ROOT / ".env.example", override=False)


def _expand_local_origin(origin: str) -> list[str]:
    result = [origin]
    parsed = urlparse(origin)
    if parsed.scheme and parsed.hostname:
        port_part = f":{parsed.port}" if parsed.port else ""
        if parsed.hostname == "localhost":
            result.append(f"{parsed.scheme}://127.0.0.1{port_part}")
        elif parsed.hostname == "127.0.0.1":
            result.append(f"{parsed.scheme}://localhost{port_part}")
    return result


def _build_cors_origins(app_host: str, app_port: int) -> tuple[str, ...]:
    origins: list[str] = [
        f"http://127.0.0.1:{app_port}",
        f"http://localhost:{app_port}",
    ]
    if app_host not in {"", "0.0.0.0", "::", "127.0.0.1", "localhost"}:
        origins.append(f"http://{app_host}:{app_port}")

    legacy_origin = os.getenv("FRONTEND_ORIGIN", "").strip()
    if legacy_origin:
        origins.extend(_expand_local_origin(legacy_origin))

    extra_origins = os.getenv("CORS_ORIGINS", "")
    for item in extra_origins.split(","):
        cleaned = item.strip()
        if cleaned:
            origins.extend(_expand_local_origin(cleaned))

    return tuple(dict.fromkeys(origins))


_load_env_files()
_APP_HOST = os.getenv("APP_HOST", "127.0.0.1")
_APP_PORT = int(os.getenv("APP_PORT", "8000"))


@dataclass(frozen=True)
class Settings:
    app_env: str = os.getenv("APP_ENV", "development")
    app_host: str = _APP_HOST
    app_port: int = _APP_PORT
    app_reload: bool = _bool_from_env("APP_RELOAD", True)
    cors_origins: tuple[str, ...] = field(
        default_factory=lambda: _build_cors_origins(_APP_HOST, _APP_PORT)
    )
    frontend_dist_dir: Path = REPOSITORY_ROOT / "frontend" / "dist"
    database_path: Path = _path_from_env(
        os.getenv("DATABASE_PATH", "backend/data/content_manager.db")
    )
    admin_email: str = os.getenv("ADMIN_EMAIL", "admin@example.com")
    admin_password: str = os.getenv("ADMIN_PASSWORD", "admin1234")
    admin_name: str = os.getenv("ADMIN_NAME", "内容管理员")
    session_ttl_hours: int = int(os.getenv("SESSION_TTL_HOURS", "24"))


settings = Settings()
