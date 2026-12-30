"""Small SQLite data access layer used by the starter application."""

from __future__ import annotations

import sqlite3
from collections.abc import Generator
from contextlib import contextmanager
from datetime import datetime, timezone

from .config import settings
from .security import hash_password


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


@contextmanager
def connection() -> Generator[sqlite3.Connection, None, None]:
    settings.database_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(settings.database_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db() -> None:
    with connection() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                email TEXT NOT NULL UNIQUE,
                display_name TEXT NOT NULL,
                password_hash TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS sessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                token_hash TEXT NOT NULL UNIQUE,
                expires_at TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_sessions_token_hash ON sessions(token_hash);
            CREATE TABLE IF NOT EXISTS content_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'draft',
                created_at TEXT NOT NULL
            );
            """
        )
        existing = conn.execute(
            "SELECT id FROM users WHERE lower(email) = lower(?)", (settings.admin_email,)
        ).fetchone()
        if existing is None:
            conn.execute(
                "INSERT INTO users(email, display_name, password_hash, created_at) VALUES (?, ?, ?, ?)",
                (
                    settings.admin_email.lower(),
                    settings.admin_name,
                    hash_password(settings.admin_password),
                    utc_now(),
                ),
            )


def get_user_by_email(email: str) -> sqlite3.Row | None:
    with connection() as conn:
        return conn.execute(
            "SELECT id, email, display_name, password_hash FROM users WHERE lower(email) = lower(?)",
            (email.strip(),),
        ).fetchone()


def get_user_by_token_hash(token_hash: str) -> sqlite3.Row | None:
    with connection() as conn:
        return conn.execute(
            """
            SELECT users.id, users.email, users.display_name, sessions.token_hash, sessions.expires_at
            FROM sessions JOIN users ON users.id = sessions.user_id
            WHERE sessions.token_hash = ?
            """,
            (token_hash,),
        ).fetchone()


def save_session(user_id: int, token_hash: str, expires_at: str) -> None:
    with connection() as conn:
        conn.execute(
            "INSERT INTO sessions(user_id, token_hash, expires_at, created_at) VALUES (?, ?, ?, ?)",
            (user_id, token_hash, expires_at, utc_now()),
        )


def delete_session(token_hash: str) -> None:
    with connection() as conn:
        conn.execute("DELETE FROM sessions WHERE token_hash = ?", (token_hash,))


def list_content_items(limit: int = 50, offset: int = 0) -> list[sqlite3.Row]:
    with connection() as conn:
        return conn.execute(
            "SELECT id, title, status, created_at FROM content_items ORDER BY id DESC LIMIT ? OFFSET ?",
            (limit, offset),
        ).fetchall()


def content_summary() -> dict[str, int]:
    with connection() as conn:
        row = conn.execute(
            """
            SELECT
                COUNT(*) AS total,
                SUM(CASE WHEN status = 'draft' THEN 1 ELSE 0 END) AS drafts,
                SUM(CASE WHEN status = 'published' THEN 1 ELSE 0 END) AS published
            FROM content_items
            """
        ).fetchone()
    return {
        "total": int(row["total"] or 0),
        "drafts": int(row["drafts"] or 0),
        "published": int(row["published"] or 0),
    }
