import json
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Any

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "cache.db"
DB_PATH.parent.mkdir(parents=True, exist_ok=True)


def init() -> None:
    with connect() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS cache (
              key   TEXT PRIMARY KEY,
              value TEXT NOT NULL,
              ts    INTEGER NOT NULL
            );
            """
        )


@contextmanager
def connect():
    conn = sqlite3.connect(DB_PATH)
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def get_cached(key: str, ttl_seconds: int) -> Any | None:
    with connect() as conn:
        row = conn.execute(
            "SELECT value, ts FROM cache WHERE key = ?", (key,)
        ).fetchone()
    if not row:
        return None
    value, ts = row
    if time.time() - ts > ttl_seconds:
        return None
    return json.loads(value)


def set_cached(key: str, value: Any) -> None:
    with connect() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO cache (key, value, ts) VALUES (?, ?, ?)",
            (key, json.dumps(value, default=str), int(time.time())),
        )


def clear() -> int:
    with connect() as conn:
        cur = conn.execute("DELETE FROM cache")
        return cur.rowcount
