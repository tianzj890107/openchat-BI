"""Durable storage for uploads, using the conversation database's connection."""

import hashlib
import json
import logging
from contextlib import contextmanager
from threading import Lock

from ..report.store import ReportStorageUnavailable
from .conversation_pg import PgConfig, _connect

logger = logging.getLogger(__name__)


class PostgresReportStore:
    def __init__(self, config: PgConfig) -> None:
        self.config = config
        schema = config.schema.replace('"', '""')
        self.table = f'"{schema}".bi_agent_reports'
        self._ready = False
        self._lock = Lock()

    @contextmanager
    def _cursor(self):
        from psycopg import Error

        try:
            with _connect(self.config) as conn, conn.cursor() as cursor:
                yield cursor
        except Error as error:
            logger.warning("report PostgreSQL operation failed: %s", type(error).__name__)
            raise ReportStorageUnavailable("附件存储暂不可用，请稍后重试") from error

    def _ensure_table(self) -> None:
        with self._lock:
            if self._ready:
                return
            with self._cursor() as cursor:
                cursor.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", (self.table,))
                cursor.execute(f"""CREATE TABLE IF NOT EXISTS {self.table} (
                    id text PRIMARY KEY,
                    summary jsonb NOT NULL,
                    parsed jsonb NOT NULL,
                    original bytea NOT NULL,
                    sha256 text NOT NULL,
                    archived_at timestamptz
                )""")
            self._ready = True

    def save(self, summary: dict, parsed: dict, data: bytes) -> bool:
        self._ensure_table()
        with self._cursor() as cursor:
            cursor.execute(
                f"""INSERT INTO {self.table} (id, summary, parsed, original, sha256)
                    VALUES (%s, %s::jsonb, %s::jsonb, %s, %s)
                    ON CONFLICT (id) DO NOTHING""",
                (summary["id"], json.dumps(summary), json.dumps(parsed), data, hashlib.sha256(data).hexdigest()),
            )
            return cursor.rowcount == 1

    def get(self, rid: str) -> tuple[dict, bool] | None:
        """Return parsed content and the archive marker; never read the original bytes."""
        self._ensure_table()
        with self._cursor() as cursor:
            cursor.execute(f"SELECT parsed, archived_at IS NOT NULL FROM {self.table} WHERE id = %s", (rid,))
            return cursor.fetchone()

    def list(self) -> list[tuple[dict, bool]]:
        self._ensure_table()
        with self._cursor() as cursor:
            cursor.execute(f"SELECT summary, archived_at IS NOT NULL FROM {self.table}")
            return cursor.fetchall()

    def archive(self, rid: str) -> bool:
        self._ensure_table()
        with self._cursor() as cursor:
            cursor.execute(
                f"UPDATE {self.table} SET archived_at = now() WHERE id = %s AND archived_at IS NULL", (rid,),
            )
            return cursor.rowcount == 1
