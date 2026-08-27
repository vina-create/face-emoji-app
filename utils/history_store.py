from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Any
from urllib.parse import quote

from backend.config import DB_FALLBACK_PATHS, DB_PATH, SNAPSHOT_PATH
from utils.logger import get_logger

logger = get_logger("history_store")
_ACTIVE_DB_PATH: Path | None = None


def _snapshot_payload(row: sqlite3.Row | dict[str, Any]) -> dict[str, Any] | None:
    item = dict(row)
    filename = item.get("filename", "")
    if not filename or not (Path(SNAPSHOT_PATH) / filename).exists():
        return None
    encoded = quote(filename)
    item["path"] = f"/snapshots/{encoded}"
    item["download_path"] = f"/snapshots/{encoded}?download=1"
    return item


def get_active_db_path() -> Path:
    global _ACTIVE_DB_PATH
    if _ACTIVE_DB_PATH is not None:
        return _ACTIVE_DB_PATH

    candidates = [Path(DB_PATH), *[Path(path) for path in DB_FALLBACK_PATHS]]
    last_error: Exception | None = None

    for index, candidate in enumerate(candidates):
        try:
            candidate.parent.mkdir(parents=True, exist_ok=True)
            conn = sqlite3.connect(str(candidate))
            conn.execute("CREATE TABLE IF NOT EXISTS __healthcheck(id INTEGER PRIMARY KEY)")
            conn.commit()
            conn.execute("DROP TABLE IF EXISTS __healthcheck")
            conn.commit()
            conn.close()
            _ACTIVE_DB_PATH = candidate
            if index > 0:
                logger.warning(
                    "Primary SQLite path unavailable; using fallback database at %s",
                    candidate,
                )
            return candidate
        except Exception as exc:
            last_error = exc

    raise RuntimeError("Unable to initialize SQLite database path") from last_error


@contextmanager
def _connect():
    conn = sqlite3.connect(str(get_active_db_path()))
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def _utc_now() -> str:
    return datetime.utcnow().isoformat()


def init_db() -> None:
    with _connect() as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS sessions(
                id TEXT PRIMARY KEY,
                started_at TEXT,
                ended_at TEXT,
                summary_json TEXT
            )
            """
        )
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS readings(
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT,
                emotion TEXT,
                confidence REAL,
                face_count INTEGER,
                timestamp TEXT
            )
            """
        )
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS snapshots(
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT,
                filename TEXT,
                emotion TEXT,
                timestamp TEXT
            )
            """
        )
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS badges(
                id TEXT PRIMARY KEY,
                title TEXT,
                description TEXT,
                svg_data TEXT,
                session_id TEXT,
                claimed_at TEXT
            )
            """
        )
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_readings_session_id ON readings(session_id)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_snapshots_session_id ON snapshots(session_id)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_badges_session_id ON badges(session_id)")


def save_reading(
    session_id: str,
    emotion: str,
    confidence: float,
    face_count: int,
    timestamp: str | None = None,
) -> None:
    if not session_id:
        return
    with _connect() as conn:
        conn.execute(
            """
            INSERT INTO readings (session_id, emotion, confidence, face_count, timestamp)
            VALUES (?, ?, ?, ?, ?)
            """,
            (session_id, emotion, confidence, face_count, timestamp or _utc_now()),
        )


def fetch_last_n(session_id: str, n: int = 60) -> list[dict[str, Any]]:
    with _connect() as conn:
        rows = conn.execute(
            """
            SELECT session_id, emotion, confidence, face_count, timestamp
            FROM readings
            WHERE session_id = ?
            ORDER BY id DESC
            LIMIT ?
            """,
            (session_id, n),
        ).fetchall()
    return [dict(row) for row in reversed(rows)]


def save_session(
    session_id: str,
    started_at: str,
    ended_at: str,
    summary_dict: dict[str, Any],
) -> None:
    with _connect() as conn:
        conn.execute(
            """
            INSERT INTO sessions (id, started_at, ended_at, summary_json)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                started_at = excluded.started_at,
                ended_at = excluded.ended_at,
                summary_json = excluded.summary_json
            """,
            (session_id, started_at, ended_at, json.dumps(summary_dict)),
        )


def fetch_session(session_id: str) -> dict[str, Any] | None:
    with _connect() as conn:
        session_row = conn.execute("SELECT * FROM sessions WHERE id = ?", (session_id,)).fetchone()
        if not session_row:
            return None
        readings = conn.execute(
            """
            SELECT emotion, confidence, face_count, timestamp
            FROM readings
            WHERE session_id = ?
            ORDER BY id ASC
            """,
            (session_id,),
        ).fetchall()
        snapshots = conn.execute(
            """
            SELECT filename, emotion, timestamp
            FROM snapshots
            WHERE session_id = ?
            ORDER BY id DESC
            """,
            (session_id,),
        ).fetchall()
        badges = conn.execute(
            """
            SELECT id, title, description, svg_data, claimed_at
            FROM badges
            WHERE session_id = ?
            ORDER BY claimed_at DESC
            """,
            (session_id,),
        ).fetchall()
    summary = json.loads(session_row["summary_json"]) if session_row["summary_json"] else {}
    return {
        "id": session_row["id"],
        "started_at": session_row["started_at"],
        "ended_at": session_row["ended_at"],
        "summary": summary,
        "readings": [dict(row) for row in readings],
        "snapshots": [payload for row in snapshots if (payload := _snapshot_payload(row))],
        "badges": [dict(row) for row in badges],
    }


def list_sessions(limit: int = 200) -> list[dict[str, Any]]:
    with _connect() as conn:
        rows = conn.execute(
            """
            SELECT * FROM sessions
            ORDER BY started_at DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
    items: list[dict[str, Any]] = []
    for row in rows:
        items.append(
            {
                "id": row["id"],
                "started_at": row["started_at"],
                "ended_at": row["ended_at"],
                "summary": json.loads(row["summary_json"]) if row["summary_json"] else {},
            }
        )
    return items


def save_snapshot_record(
    session_id: str,
    filename: str,
    emotion: str,
    timestamp: str | None = None,
) -> None:
    if not session_id:
        return
    with _connect() as conn:
        conn.execute(
            """
            INSERT INTO snapshots (session_id, filename, emotion, timestamp)
            VALUES (?, ?, ?, ?)
            """,
            (session_id, filename, emotion, timestamp or _utc_now()),
        )


def fetch_snapshots(session_id: str | None = None, limit: int | None = None) -> list[dict[str, Any]]:
    query = "SELECT session_id, filename, emotion, timestamp FROM snapshots"
    params: tuple[Any, ...]
    if session_id:
        query += " WHERE session_id = ?"
        params = (session_id,)
    else:
        params = ()
    query += " ORDER BY id DESC"
    if limit is not None:
        query += " LIMIT ?"
        params = (*params, int(limit))
    with _connect() as conn:
        rows = conn.execute(query, params).fetchall()
    return [payload for row in rows if (payload := _snapshot_payload(row))]


def save_badge_claim(
    badge_id: str,
    title: str,
    description: str,
    svg_data: str,
    session_id: str | None,
    claimed_at: str | None = None,
) -> None:
    with _connect() as conn:
        conn.execute(
            """
            INSERT INTO badges (id, title, description, svg_data, session_id, claimed_at)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                title = excluded.title,
                description = excluded.description,
                svg_data = excluded.svg_data,
                session_id = excluded.session_id,
                claimed_at = excluded.claimed_at
            """,
            (badge_id, title, description, svg_data, session_id, claimed_at or _utc_now()),
        )


def fetch_badges(session_id: str | None = None) -> list[dict[str, Any]]:
    query = "SELECT id, title, description, svg_data, session_id, claimed_at FROM badges"
    params: tuple[Any, ...]
    if session_id:
        query += " WHERE session_id = ?"
        params = (session_id,)
    else:
        params = ()
    query += " ORDER BY claimed_at DESC"
    with _connect() as conn:
        rows = conn.execute(query, params).fetchall()
    return [dict(row) for row in rows]


def clear_session(session_id: str) -> None:
    with _connect() as conn:
        conn.execute("DELETE FROM readings WHERE session_id = ?", (session_id,))
        conn.execute("DELETE FROM snapshots WHERE session_id = ?", (session_id,))
        conn.execute("DELETE FROM badges WHERE session_id = ?", (session_id,))
        conn.execute("DELETE FROM sessions WHERE id = ?", (session_id,))
