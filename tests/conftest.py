"""Shared Cockpit session fixtures. Tests never connect to configured live PG."""

from contextlib import contextmanager
from copy import deepcopy
import json
import os
import uuid

import pytest
from fastapi import HTTPException


class MemoryCockpitStore:
    def __init__(self):
        self.rows = {}

    def list(self, owner):
        return [{"id": sid, "title": row["title"]} for (candidate, sid), row in self.rows.items()
                if candidate == owner and not row["archived_at"]]

    def get(self, owner, sid, connection=None):
        return deepcopy(self.rows.get((owner, sid)))

    @contextmanager
    def locked(self, owner, sid):
        yield object()

    def checkpoint(self, connection, owner, sid, title, runtime):
        row = self.rows.setdefault((owner, sid), {"id": sid, "title": title, "updated": "", "turns": [],
                                                 "runtime": {}, "revision": 0, "archived_at": None})
        row["runtime"] = deepcopy(runtime)
        row["revision"] += 1
        return row["revision"]

    def save_turns(self, owner, sid, revision, turns):
        row = self.rows.get((owner, sid))
        if not row or row["archived_at"] or row["revision"] != revision:
            raise HTTPException(409, "会话状态已变化")
        row["turns"] = deepcopy(turns)

    def archive(self, owner, sid):
        row = self.rows.get((owner, sid))
        if row is None:
            raise HTTPException(404, "未找到该 360 会话")
        row["archived_at"] = "2026-12-11"

    def import_legacy(self, owner, sid, root):
        path = root / f"{sid}.json"
        if path.is_file() and (owner, sid) not in self.rows:
            record = json.loads(path.read_text())
            self.rows[(owner, sid)] = {"id": sid, "title": record["title"], "updated": "",
                                       "turns": record["turns"], "runtime": {}, "revision": 0, "archived_at": None}


@pytest.fixture
def cockpit_sessions(monkeypatch):
    from bi_agent.web import app as web
    from bi_agent.web.cockpit_sessions import CockpitOwner, CockpitSessionStore
    from bi_agent.web.conversation_pg import PgConfig, _connect

    monkeypatch.setenv("COCKPIT_SESSION_GATEWAY_SECRET", "test-only-key")
    monkeypatch.delenv("COCKPIT_LEGACY_OWNER_MAP", raising=False)
    socket = os.environ.get("COCKPIT_TEST_PG_SOCKET", "")
    if socket:
        # Only a Unix socket in the isolated test directory is accepted.
        assert socket.startswith(("/tmp/cockpit-session-postgres.", "/private/tmp/cockpit-session-postgres."))
        config = PgConfig(socket, 5432, "postgres", "cockpit_test", "", "test_" + uuid.uuid4().hex)
        with _connect(config) as connection:
            connection.execute(f'CREATE SCHEMA "{config.schema}"')
        store = CockpitSessionStore(config)
        store.ensure_table()
    else:
        store = MemoryCockpitStore()
    monkeypatch.setattr(web, "cockpit_store", lambda: store)
    return store, CockpitOwner("alpha", "alice"), {
        "X-User-Id": "alice", "X-Tenant-Id": "alpha", "X-Cockpit-Identity-Key": "test-only-key",
    }
