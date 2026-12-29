"""Lightweight SQLite / PostgreSQL (Supabase) compatibility layer."""

from __future__ import annotations

import os
import re
import sqlite3
from typing import Any

try:
    import psycopg
    from psycopg.rows import dict_row
except ImportError:  # Local fallback if psycopg isn't installed yet
    psycopg = None
    dict_row = None

INTEGRITY_ERRORS: tuple[type[BaseException], ...] = (
    (sqlite3.IntegrityError, psycopg.IntegrityError)
    if psycopg is not None
    else (sqlite3.IntegrityError,)
)


def is_postgres() -> bool:
    return bool(os.environ.get("DATABASE_URL", "").strip())


def _adapt_sql(sql: str, params: Any) -> tuple[str, Any, bool]:
    """Translate SQLite placeholders/clauses into PostgreSQL equivalents."""
    cleaned = sql.strip()
    is_insert = cleaned.upper().startswith("INSERT ")

    if "INSERT OR IGNORE INTO" in cleaned.upper():
        cleaned = re.sub(r"INSERT\s+OR\s+IGNORE\s+INTO", "INSERT INTO", cleaned, flags=re.IGNORECASE)
        if "ON CONFLICT" not in cleaned.upper():
            cleaned = cleaned.rstrip(";") + " ON CONFLICT DO NOTHING"

    if is_insert and "RETURNING " not in cleaned.upper() and "ON CONFLICT" not in cleaned.upper():
        # Only tables with an `id` column need lastrowid; session tables use `token` PK
        if not re.search(r"INSERT\s+INTO\s+(?:public\.)?(?:patient_sessions|staff_sessions)\b", cleaned, re.IGNORECASE):
            cleaned = cleaned.rstrip(";") + " RETURNING id"
            expects_id = True
        else:
            expects_id = False
    else:
        expects_id = False

    if isinstance(params, dict):
        cleaned = re.sub(r":([a-zA-Z_][a-zA-Z0-9_]*)", r"%(\1)s", cleaned)
    else:
        cleaned = cleaned.replace("?", "%s")

    return cleaned, params, expects_id


class PgCursorWrapper:
    def __init__(self, cur: Any, lastrowid: int | None = None) -> None:
        self._cur = cur
        self.lastrowid = lastrowid

    def fetchone(self) -> Any:
        row = self._cur.fetchone()
        if row is not None and len(row) == 1:
            # Support both row[0] and row['col'] just like sqlite3.Row
            return _FlexRow(row)
        return _FlexRow(row) if row is not None else None

    def fetchall(self) -> list[Any]:
        return [_FlexRow(r) for r in self._cur.fetchall()]


class _FlexRow(dict):
    """Dict row that also supports integer indexing like sqlite3.Row (`row[0]`)."""

    def __getitem__(self, key: Any) -> Any:
        if isinstance(key, int):
            return list(self.values())[key]
        return super().__getitem__(key)


class PgConnectionWrapper:
    def __init__(self, conn: Any) -> None:
        self._conn = conn

    def execute(self, sql: str, params: Any = ()) -> PgCursorWrapper:
        upper = sql.strip().upper()
        if upper.startswith("PRAGMA "):
            return PgCursorWrapper(_DummyCursor(), None)

        adapted_sql, adapted_params, expects_id = _adapt_sql(sql, params)
        cur = self._conn.cursor()
        if adapted_params:
            cur.execute(adapted_sql, adapted_params)
        else:
            cur.execute(adapted_sql)

        lastrowid = None
        if expects_id:
            row = cur.fetchone()
            if row:
                lastrowid = int(row["id"])
        return PgCursorWrapper(cur, lastrowid=lastrowid)

    def executescript(self, _sql: str) -> None:
        # Cloud Postgres schema is managed via Supabase migrations
        return None

    def commit(self) -> None:
        self._conn.commit()

    def rollback(self) -> None:
        self._conn.rollback()

    def close(self) -> None:
        self._conn.close()


class _DummyCursor:
    def fetchone(self) -> None:
        return None

    def fetchall(self) -> list[Any]:
        return []


def open_postgres_connection() -> PgConnectionWrapper:
    db_url = os.environ.get("DATABASE_URL", "").strip()
    if psycopg is None:
        raise RuntimeError(
            "psycopg is not installed. Run: pip install 'psycopg[binary]>=3.2.0'"
        )
    if "sslmode=" not in db_url:
        sep = "&" if "?" in db_url else "?"
        db_url = f"{db_url}{sep}sslmode=require"
    conn = psycopg.connect(db_url, row_factory=dict_row)
    return PgConnectionWrapper(conn)
