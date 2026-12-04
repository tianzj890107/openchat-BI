"""PostgreSQL mirror for chat history.

Files stay the runtime source (fast, self-contained); every save is also
upserted into a small PG table so a new container/deployment can restore the
history before the file store starts.
"""
from __future__ import annotations

import json
import logging
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Optional

logger = logging.getLogger(__name__)

TABLE = "bi_agent_conversations"


def _env(name: str) -> str:
    return str(os.environ.get(name, "") or "").strip().strip("'").strip('"')


def _pick(*names: str) -> str:
    for name in names:
        value = _env(name)
        if value:
            return value
    return ""


@dataclass(frozen=True)
class PgConfig:
    host: str
    port: int
    database: str
    user: str
    password: str
    schema: str
    connect_timeout: int = 5


def config() -> Optional[PgConfig]:
    """Conversation PG, falling back to the cockpit Process360 PG credentials."""
    enabled = _env("CONVERSATION_STORE").lower() in {"postgres", "pg"}
    host = _pick("CONVERSATION_PG_HOST", "PROCESS360_PG_HOST", "WORKBENCH_PG_HOST")
    if not host or (not enabled and not _env("CONVERSATION_PG_HOST")):
        return None
    try:
        port = int(_pick("CONVERSATION_PG_PORT", "PROCESS360_PG_PORT", "WORKBENCH_PG_PORT") or 5432)
    except ValueError:
        port = 5432
    return PgConfig(
        host=host,
        port=port,
        database=_pick("CONVERSATION_PG_DATABASE", "PROCESS360_PG_DATABASE", "WORKBENCH_PG_DATABASE"),
        user=_pick("CONVERSATION_PG_USER", "PROCESS360_PG_USER", "WORKBENCH_PG_USER"),
        password=_pick("CONVERSATION_PG_PASSWORD", "PROCESS360_PG_PASSWORD", "WORKBENCH_PG_PASSWORD"),
        schema=_pick("CONVERSATION_PG_SCHEMA", "PROCESS360_PG_SCHEMA", "WORKBENCH_PG_SCHEMA") or "ded_public",
        connect_timeout=max(1, min(int(_env("CONVERSATION_PG_CONNECT_TIMEOUT") or 5), 30)),
    )


def _connect(cfg: PgConfig):
    import psycopg  # lazy: only needed when the mirror is configured

    return psycopg.connect(
        host=cfg.host, port=cfg.port, dbname=cfg.database,
        user=cfg.user, password=cfg.password, connect_timeout=cfg.connect_timeout,
    )


def ensure_table(cfg: PgConfig) -> None:
    with _connect(cfg) as conn:
        with conn.cursor() as cur:
            cur.execute(f'CREATE SCHEMA IF NOT EXISTS "{cfg.schema}"')
            cur.execute(
                f'''CREATE TABLE IF NOT EXISTS "{cfg.schema}".{TABLE} (
                    kind text NOT NULL,
                    id text NOT NULL,
                    title text NOT NULL DEFAULT '',
                    payload jsonb NOT NULL,
                    updated_at timestamptz NOT NULL DEFAULT now(),
                    PRIMARY KEY (kind, id)
                )'''
            )
            cur.execute(
                f'CREATE INDEX IF NOT EXISTS {TABLE}_{"kind_updated"} '
                f'ON "{cfg.schema}".{TABLE} (kind, updated_at DESC)'
            )


def upsert(kind: str, conversation_id: str, payload: dict[str, Any], *, title: str = "") -> bool:
    cfg = config()
    if cfg is None or not conversation_id:
        return False
    try:
        with _connect(cfg) as conn, conn.cursor() as cur:
            cur.execute(
                f'''INSERT INTO "{cfg.schema}".{TABLE} (kind, id, title, payload, updated_at)
                    VALUES (%s,%s,%s,%s::jsonb, now())
                    ON CONFLICT (kind, id) DO UPDATE SET
                      title=EXCLUDED.title, payload=EXCLUDED.payload, updated_at=now()''',
                (kind, conversation_id, title[:200], json.dumps(payload, ensure_ascii=False)),
            )
        return True
    except Exception as exc:  # never break a chat turn because the mirror is down
        logger.warning("conversation PG mirror upsert failed: %s", exc)
        return False


def delete(kind: str, conversation_id: str) -> None:
    cfg = config()
    if cfg is None or not conversation_id:
        return
    try:
        with _connect(cfg) as conn, conn.cursor() as cur:
            cur.execute(f'DELETE FROM "{cfg.schema}".{TABLE} WHERE kind=%s AND id=%s', (kind, conversation_id))
    except Exception as exc:
        logger.warning("conversation PG mirror delete failed: %s", exc)


def restore(cwd: str | Path) -> dict[str, int]:
    """Write PG-only records back into the file store before it is opened."""
    cfg = config()
    if cfg is None:
        return {"workbench": 0, "analysis360": 0}
    roots = {
        "workbench": Path(cwd) / "dataset" / "conversations",
        "analysis360": Path(cwd) / "dataset" / "analysis360-history",
    }
    restored = {"workbench": 0, "analysis360": 0}
    try:
        with _connect(cfg) as conn, conn.cursor() as cur:
            cur.execute(f'SELECT kind, id, payload, updated_at FROM "{cfg.schema}".{TABLE}')
            rows = cur.fetchall()
    except Exception as exc:
        logger.warning("conversation PG restore skipped: %s", exc)
        return restored
    for kind, conversation_id, payload, updated_at in rows:
        root = roots.get(kind)
        if root is None:
            continue
        root.mkdir(parents=True, exist_ok=True)
        target = root / f"{conversation_id}.json"
        try:
            # A local file newer than the mirror (e.g. saved before the mirror
            # was enabled) must not be overwritten by an older PG row.
            if target.is_file():
                local_mtime = target.stat().st_mtime
                mirror_ts = updated_at.timestamp() if hasattr(updated_at, "timestamp") else 0
                if local_mtime >= mirror_ts:
                    continue
            target.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
            restored[kind] = restored.get(kind, 0) + 1
        except OSError as exc:
            logger.warning("conversation PG restore write failed for %s: %s", conversation_id, exc)
    if any(restored.values()):
        logger.info("conversation PG restore: %s", restored)
    return restored
