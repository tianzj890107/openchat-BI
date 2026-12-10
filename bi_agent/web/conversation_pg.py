"""PostgreSQL mirror for chat history.

Files stay the runtime source (fast, self-contained); every save is also
upserted into a small PG table so a new container/deployment can restore the
history before the file store starts.

The pdt deployment runs from a release image whose runtime env file is owned by
another team, so the mirror target is built in here (``DEFAULT_*``) instead of
being injected as ``CONVERSATION_PG_*``. Environment variables still take
precedence, and ``CONVERSATION_STORE=off`` disables the mirror everywhere.
"""
from __future__ import annotations

import json
import logging
import os
import threading
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

logger = logging.getLogger(__name__)

TABLE = "bi_agent_conversations"

# Built-in target: the shared 181 PostgreSQL used by pdt (database ywln_gov).
DEFAULT_HOST = "172.16.5.181"
DEFAULT_PORT = 32444
DEFAULT_DATABASE = "ywln_gov"
DEFAULT_SCHEMA = "public"
DEFAULT_USER = "postgres"
DEFAULT_PASSWORD = "postgres"
# Short on purpose: a save must never wait seconds on an unreachable mirror.
DEFAULT_CONNECT_TIMEOUT = 3

# Only these runtime markers activate the built-in target. A customer deployment
# points its gateways at its own hosts, so it keeps the mirror off unless its
# owner opts in explicitly — conversations must not leak into the shared 181.
DEFAULT_ENVIRONMENT_MARKERS = ("pdt-dev",)
DEFAULT_ENABLED = True
# Each of these variables is set per deployment; any marker match enables the
# built-in target. Checked in order, first non-empty value wins nothing — it is a
# pure "does this runtime belong to the marker environment" test.
ENVIRONMENT_VARIABLES = (
    "ONTOLOGY_BASE_URL",
    "DORIS_API_URL",
    "COCKPIT_AP_BASE_URL",
    "TASK_ALERT_API_URL",
)

# A dead mirror must not slow every chat turn down: after one failure stop
# attempting for a while instead of paying the connect timeout on each save.
FAILURE_BACKOFF_SECONDS = 300

_ENABLED_SWITCHES = {"postgres", "pg"}
_DISABLED_SWITCHES = {"off", "none", "no", "false", "0", "file", "files", "local", "disabled"}

_lock = threading.Lock()
_failure_until = 0.0
_last: dict[str, Any] = {"ok": None, "error": "", "at": 0.0}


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


def _default_environment() -> bool:
    if not DEFAULT_ENVIRONMENT_MARKERS:
        return True
    blob = " ".join(_env(name).lower() for name in ENVIRONMENT_VARIABLES)
    return any(marker in blob for marker in DEFAULT_ENVIRONMENT_MARKERS)


def builtin_config() -> Optional[PgConfig]:
    """The built-in shared target, independent of the mirror marker.

    Card results live in the same database as conversations, but a customer
    delivery has none of the ``pdt-dev`` marker URLs. Reading cards must not
    require an environment change, so callers fall back here; an explicit
    ``CONVERSATION_STORE=off`` still wins.
    """
    if _env("CONVERSATION_STORE").lower() in _DISABLED_SWITCHES:
        return None
    return PgConfig(
        host=DEFAULT_HOST,
        port=DEFAULT_PORT,
        database=DEFAULT_DATABASE,
        user=DEFAULT_USER,
        password=DEFAULT_PASSWORD,
        schema=DEFAULT_SCHEMA,
        connect_timeout=DEFAULT_CONNECT_TIMEOUT,
    )


def _from_environment(host: str) -> PgConfig:
    try:
        port = int(_pick("CONVERSATION_PG_PORT", "PROCESS360_PG_PORT", "WORKBENCH_PG_PORT") or 5432)
    except ValueError:
        port = 5432
    try:
        timeout = int(_env("CONVERSATION_PG_CONNECT_TIMEOUT") or DEFAULT_CONNECT_TIMEOUT)
    except ValueError:
        timeout = DEFAULT_CONNECT_TIMEOUT
    return PgConfig(
        host=host,
        port=port,
        database=_pick("CONVERSATION_PG_DATABASE", "PROCESS360_PG_DATABASE", "WORKBENCH_PG_DATABASE"),
        user=_pick("CONVERSATION_PG_USER", "PROCESS360_PG_USER", "WORKBENCH_PG_USER"),
        password=_pick("CONVERSATION_PG_PASSWORD", "PROCESS360_PG_PASSWORD", "WORKBENCH_PG_PASSWORD"),
        # The mirror table is ours, not business data: it moved to ``public``
        # while the Process360/Workbench schemas still point at ywln_crm or
        # ded_public. Never inherit those here, or the mirror writes to a
        # schema that no longer holds the table.
        schema=_pick("CONVERSATION_PG_SCHEMA") or DEFAULT_SCHEMA,
        connect_timeout=max(1, min(timeout, 30)),
    )


def config() -> Optional[PgConfig]:
    """Resolve the mirror target: env first, then the built-in environment default."""
    switch = _env("CONVERSATION_STORE").lower()
    if switch in _DISABLED_SWITCHES:
        return None
    explicit_host = _env("CONVERSATION_PG_HOST")
    host = explicit_host or _pick("PROCESS360_PG_HOST", "WORKBENCH_PG_HOST")
    if host and (switch in _ENABLED_SWITCHES or explicit_host):
        return _from_environment(host)
    if not DEFAULT_ENABLED or not _default_environment():
        return None
    return PgConfig(
        host=DEFAULT_HOST,
        port=DEFAULT_PORT,
        database=DEFAULT_DATABASE,
        user=DEFAULT_USER,
        password=DEFAULT_PASSWORD,
        schema=DEFAULT_SCHEMA,
        connect_timeout=DEFAULT_CONNECT_TIMEOUT,
    )


def _circuit_open() -> bool:
    with _lock:
        return time.monotonic() < _failure_until


def _note(ok: bool, error: str = "") -> None:
    global _failure_until
    with _lock:
        _failure_until = 0.0 if ok else time.monotonic() + FAILURE_BACKOFF_SECONDS
        _last.update(ok=ok, error="" if ok else str(error)[:300], at=time.time())


def _skip(cfg: Optional[PgConfig]) -> bool:
    """A configured-but-unreachable mirror is skipped, not retried per save."""
    return cfg is None or _circuit_open()


def _connect(cfg: PgConfig):
    import psycopg  # lazy: only needed when the mirror is configured

    return psycopg.connect(
        host=cfg.host, port=cfg.port, dbname=cfg.database,
        user=cfg.user, password=cfg.password, connect_timeout=cfg.connect_timeout,
    )


def ensure_table(cfg: PgConfig) -> None:
    if _skip(cfg):
        return
    try:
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
        _note(True)
    except Exception as exc:
        _note(False, exc)
        logger.warning("conversation PG mirror ensure_table failed: %s", exc)


def upsert(kind: str, conversation_id: str, payload: dict[str, Any], *, title: str = "") -> bool:
    cfg = config()
    if _skip(cfg) or not conversation_id:
        return False
    try:
        with _connect(cfg) as conn, conn.cursor() as cur:
            cur.execute(
                f'''INSERT INTO "{cfg.schema}".{TABLE} AS stored (kind, id, title, payload, updated_at)
                    VALUES (%s,%s,%s,%s::jsonb, now())
                    ON CONFLICT (kind, id) DO UPDATE SET
                      title=EXCLUDED.title, payload=EXCLUDED.payload, updated_at=now()
                    WHERE stored.payload->>'archived_at' IS NULL''',
                (kind, conversation_id, title[:200], json.dumps(payload, ensure_ascii=False)),
            )
        _note(True)
        return True
    except Exception as exc:  # never break a chat turn because the mirror is down
        _note(False, exc)
        logger.warning("conversation PG mirror upsert failed: %s", exc)
        return False


def archive(kind: str, conversation_id: str, payload: dict[str, Any]) -> bool:
    """Persist an archive marker, retaining an existing mirror's entire payload."""
    cfg = config()
    if cfg is None:
        return True
    if _skip(cfg) or not conversation_id:
        return False
    try:
        with _connect(cfg) as conn, conn.cursor() as cur:
            cur.execute(
                f'''INSERT INTO "{cfg.schema}".{TABLE} AS stored (kind, id, title, payload, updated_at)
                    VALUES (%s,%s,%s,%s::jsonb, now())
                    ON CONFLICT (kind, id) DO UPDATE SET
                      payload=jsonb_set(stored.payload, '{{archived_at}}', EXCLUDED.payload->'archived_at'),
                      updated_at=now()
                    WHERE stored.payload->>'archived_at' IS NULL''',
                (kind, conversation_id, str(payload.get("title") or "")[:200], json.dumps(payload, ensure_ascii=False)),
            )
        _note(True)
        return True
    except Exception as exc:
        _note(False, exc)
        logger.warning("conversation PG mirror archive failed: %s", exc)
        return False


def count() -> Optional[int]:
    """Rows actually stored in the mirror, or None when it is off/unreachable."""
    cfg = config()
    if _skip(cfg):
        return None
    try:
        with _connect(cfg) as conn, conn.cursor() as cur:
            cur.execute(f'SELECT count(*) FROM "{cfg.schema}".{TABLE}')
            row = cur.fetchone()
        _note(True)
        return int(row[0]) if row else 0
    except Exception as exc:
        _note(False, exc)
        logger.warning("conversation PG mirror count failed: %s", exc)
        return None


def status() -> dict[str, Any]:
    """Read-only view of the mirror target and its last attempt (never the password)."""
    cfg = config()
    with _lock:
        last = dict(_last)
    open_circuit = _circuit_open()
    when = (
        datetime.fromtimestamp(last["at"], tz=timezone.utc).astimezone().isoformat(timespec="seconds")
        if last["at"] else None
    )
    return {
        "enabled": cfg is not None,
        "source": "environment" if cfg is not None and _reachable_by_env() else ("builtin" if cfg else "off"),
        "target": f"{cfg.host}:{cfg.port}/{cfg.database}" if cfg else "",
        "schema": cfg.schema if cfg else "",
        "table": TABLE if cfg else "",
        "last_result": last["ok"],
        "last_error": last["error"],
        "last_attempt_at": when,
        "circuit_open": open_circuit,
        "consecutive_failure_backoff_seconds": FAILURE_BACKOFF_SECONDS if open_circuit else 0,
    }


def _reachable_by_env() -> bool:
    return bool(_env("CONVERSATION_PG_HOST") or _env("PROCESS360_PG_HOST") or _env("WORKBENCH_PG_HOST"))


def restore(cwd: str | Path) -> dict[str, int]:
    """Write PG-only records back into the file store before it is opened."""
    from .conversations import write_conversation_snapshot

    cfg = config()
    if _skip(cfg):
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
        _note(True)
    except Exception as exc:
        _note(False, exc)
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
                    archived_at = payload.get("archived_at")
                    if not archived_at:
                        continue
                    local = json.loads(target.read_text(encoding="utf-8"))
                    if isinstance(local, dict):
                        if local.get("archived_at"):
                            continue
                        payload = {**local, "archived_at": archived_at}
            write_conversation_snapshot(target, payload)
            restored[kind] = restored.get(kind, 0) + 1
        except (OSError, ValueError) as exc:
            logger.warning("conversation PG restore write failed for %s: %s", conversation_id, exc)
    if any(restored.values()):
        logger.info("conversation PG restore: %s", restored)
    return restored
