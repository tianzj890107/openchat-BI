"""PostgreSQL storage for Cockpit sessions, scoped to a verified login."""

from __future__ import annotations

from contextlib import contextmanager, nullcontext
from dataclasses import dataclass
from datetime import datetime, timezone
from functools import lru_cache
import hashlib
import json
import logging
import os
from pathlib import Path
import re
from threading import Lock

from fastapi import HTTPException

from .. import mal_account
from . import conversation_pg


logger = logging.getLogger(__name__)
TABLE = "bi_agent_analysis360_sessions"


@dataclass(frozen=True)
class CockpitOwner:
    tenant_id: str
    user_id: str

    def key(self, session_id: str = "") -> str:
        payload = json.dumps([self.tenant_id, self.user_id, session_id])
        return hashlib.sha256(payload.encode()).hexdigest()


def verified_owner() -> CockpitOwner:
    # Only AccountMiddleware decides which account was supplied by the host.
    account = mal_account.account()
    if not account:
        raise HTTPException(400, "缺少 X-User-Account")
    # Keep numeric legacy user IDs separate even when the digits coincide.
    return CockpitOwner(mal_account.tenant_id() or "default", f"mal:{account}")


def previous_owner(owner: CockpitOwner) -> CockpitOwner | None:
    """Explicit, tenant-local aliases for existing PG rows. Never infer from request IDs."""
    path = os.getenv("COCKPIT_LEGACY_ACCOUNT_MAP")
    if not path:
        return None
    mapping = _legacy_record(Path(path))
    aliases = mapping.get(owner.tenant_id, {}) if isinstance(mapping, dict) else None
    if not isinstance(aliases, dict) or any(
        not re.fullmatch(r"[0-9]+", account) or not isinstance(old, str)
        or not old.strip() or old != old.strip() or len(old) > 128 or old.startswith("mal:")
        for account, old in aliases.items()
    ) or len(set(aliases.values())) != len(aliases):
        raise HTTPException(503, "Cockpit 旧账号归属映射无效")
    old = aliases.get(owner.user_id.removeprefix("mal:"))
    return CockpitOwner(owner.tenant_id, old) if old else None


def checked_id(value: str | None) -> str:
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", value or ""):
        raise HTTPException(400, "无效的 360 会话 ID")
    return value


def _json(value) -> str:
    return json.dumps(value, ensure_ascii=False, default=str)


class CockpitSessionStore:
    def __init__(self, config: conversation_pg.PgConfig):
        self.config = config
        self.schema = '"' + config.schema.replace('"', '""') + '"'
        self.table = f"{self.schema}.{TABLE}"
        self._ready = False
        self._setup_lock = Lock()

    @contextmanager
    def _connection(self):
        from psycopg import Error

        try:
            with conversation_pg._connect(self.config) as connection:
                yield connection
        except Error as error:
            logger.warning("Cockpit session PostgreSQL operation failed: %s", type(error).__name__)
            raise HTTPException(503, "Cockpit 会话存储暂不可用，请稍后重试") from error

    def ensure_table(self):
        with self._setup_lock:
            if self._ready:
                return
            with self._connection() as connection:
                connection.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))", (self.table,))
                connection.execute(f"""CREATE TABLE IF NOT EXISTS {self.table} (
                    tenant_id text NOT NULL, user_id text NOT NULL, session_id text NOT NULL,
                    title text NOT NULL, turns jsonb NOT NULL DEFAULT '[]'::jsonb,
                    runtime jsonb NOT NULL DEFAULT '{{}}'::jsonb, revision bigint NOT NULL DEFAULT 0,
                    updated_at timestamptz NOT NULL DEFAULT now(), archived_at timestamptz,
                    PRIMARY KEY (tenant_id, user_id, session_id)
                )""")
                connection.execute(f"""CREATE INDEX IF NOT EXISTS {TABLE}_active
                    ON {self.table} (tenant_id, user_id, updated_at DESC) WHERE archived_at IS NULL""")
            self._ready = True

    def list(self, owner: CockpitOwner, previous: CockpitOwner | None = None):
        # A current row (even if archived) shadows a legacy row with the same ID.
        with self._connection() as connection:
            rows = connection.execute(f"""SELECT s.session_id, s.title, s.updated_at FROM {self.table} s
                WHERE s.tenant_id = %s AND s.archived_at IS NULL
                  AND (s.user_id = %s OR (s.user_id = %s AND NOT EXISTS (
                      SELECT 1 FROM {self.table} newer
                      WHERE newer.tenant_id = s.tenant_id AND newer.user_id = %s
                        AND newer.session_id = s.session_id)))
                ORDER BY s.updated_at DESC, s.session_id LIMIT 40""",
                (owner.tenant_id, owner.user_id, previous.user_id if previous else None,
                 owner.user_id)).fetchall()
        return [{"id": row[0], "title": row[1], "updated": row[2].isoformat()} for row in rows]

    def get(self, owner: CockpitOwner, session_id: str, connection=None):
        with (self._connection() if connection is None else nullcontext(connection)) as active:
            row = active.execute(f"""SELECT title, turns, runtime, revision, updated_at, archived_at
                FROM {self.table} WHERE tenant_id = %s AND user_id = %s AND session_id = %s""",
                (owner.tenant_id, owner.user_id, session_id)).fetchone()
        if row is None:
            return None
        title, turns, runtime, revision, updated, archived = row
        return {"id": session_id, "title": title, "turns": turns, "runtime": runtime, "revision": revision,
                "updated": updated.isoformat(), "archived_at": archived}

    @contextmanager
    def locked(self, owner: CockpitOwner, session_id: str):
        with self._connection() as connection:
            connection.autocommit = True
            acquired, = connection.execute("SELECT pg_try_advisory_lock(hashtextextended(%s, 0))",
                                           (owner.key(session_id),)).fetchone()
            if not acquired:
                raise HTTPException(409, "当前会话正在分析，请等待完成")
            yield connection  # This dedicated connection releases the lock on close.

    def checkpoint(self, connection, owner: CockpitOwner, session_id: str, title: str, runtime: dict):
        row = connection.execute(f"""INSERT INTO {self.table} AS stored
            (tenant_id, user_id, session_id, title, runtime, revision)
            VALUES (%s, %s, %s, %s, %s::jsonb, 1)
            ON CONFLICT (tenant_id, user_id, session_id) DO UPDATE SET
                runtime = EXCLUDED.runtime, revision = stored.revision + 1, updated_at = now()
            WHERE stored.archived_at IS NULL RETURNING revision""",
            (owner.tenant_id, owner.user_id, session_id, title[:120], _json(runtime))).fetchone()
        if row is None:
            raise HTTPException(409, "会话已归档")
        return row[0]

    def save_turns(self, owner: CockpitOwner, session_id: str, revision: int, turns: list):
        with self._connection() as connection:
            row = connection.execute(f"""UPDATE {self.table} SET turns = %s::jsonb
                WHERE tenant_id = %s AND user_id = %s AND session_id = %s
                    AND revision = %s AND archived_at IS NULL RETURNING session_id""",
                (_json(turns), owner.tenant_id, owner.user_id, session_id, revision)).fetchone()
        if row is None:
            raise HTTPException(409, "会话状态已变化，请重新打开会话")

    def archive(self, owner: CockpitOwner, session_id: str):
        with self.locked(owner, session_id) as connection:
            row = connection.execute(f"""UPDATE {self.table} SET archived_at = COALESCE(archived_at, now())
                WHERE tenant_id = %s AND user_id = %s AND session_id = %s RETURNING session_id""",
                (owner.tenant_id, owner.user_id, session_id)).fetchone()
        if row is None:
            raise HTTPException(404, "未找到该 360 会话")

    def import_legacy(self, owner: CockpitOwner, session_id: str, root: Path):
        if self.get(owner, session_id) is not None:
            return
        path = root / f"{session_id}.json"
        with self._connection() as connection:
            record = _legacy_record(path)
            old_table = f"{self.schema}.{conversation_pg.TABLE}"
            mirror = None
            if connection.execute("SELECT to_regclass(%s)", (old_table,)).fetchone()[0]:
                row = connection.execute(f"SELECT payload FROM {old_table} WHERE kind = 'analysis360' AND id = %s",
                                         (session_id,)).fetchone()
                mirror = row[0] if row else None
            versions = [item for item in (record, mirror) if isinstance(item, dict)]
            if not versions:
                return
            record = max(versions, key=lambda item: _legacy_time(item.get("updated")) or datetime.min.replace(tzinfo=timezone.utc))
            archived = next((item["archived_at"] for item in versions if item.get("archived_at")), None)
            connection.execute(f"""INSERT INTO {self.table}
                (tenant_id, user_id, session_id, title, turns, updated_at, archived_at)
                VALUES (%s, %s, %s, %s, %s::jsonb, COALESCE(%s::timestamptz, now()), %s::timestamptz)
                ON CONFLICT (tenant_id, user_id, session_id) DO NOTHING""",
                (owner.tenant_id, owner.user_id, session_id, str(record.get("title") or "360 分析")[:120],
                 _json(record.get("turns") or []), _legacy_time(record.get("updated")),
                 (_legacy_time(archived) or datetime.now(timezone.utc)) if archived else None))


def _legacy_time(value):
    if not isinstance(value, str):
        return None
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError:
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


def _legacy_record(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def legacy_ids(owner: CockpitOwner):
    path = os.environ.get("COCKPIT_LEGACY_OWNER_MAP", "")
    if not path:
        return []
    mapping = _legacy_record(Path(path))
    if not isinstance(mapping, dict):
        raise HTTPException(503, "Cockpit 历史归属映射不可读")
    return [checked_id(key) for key, value in mapping.items() if value == {
        "tenant_id": owner.tenant_id, "user_id": owner.user_id,
    }]


@lru_cache(maxsize=4)
def _configured_store(config):
    return CockpitSessionStore(config)


def cockpit_store():
    config = conversation_pg.config()
    if config is None:
        raise HTTPException(503, "Cockpit 会话需要配置 PostgreSQL")
    store = _configured_store(config)
    store.ensure_table()
    return store
