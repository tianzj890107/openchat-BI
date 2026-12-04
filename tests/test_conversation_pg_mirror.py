"""Conversation PG mirror: config, upsert SQL, restore and file-store hooks."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import json
from pathlib import Path

import pytest

from bi_agent.web import conversation_pg
from bi_agent.web.conversations import ConversationStore


class FakeCursor:
    def __init__(self, sink):
        self.sink = sink

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def execute(self, sql, params=None):
        self.sink.append((sql, params))

    def fetchall(self):
        return self.sink.pop() if self.sink and isinstance(self.sink[-1], list) else []


class FakeConn:
    def __init__(self, sink, rows=None):
        self.sink = sink
        self.rows = rows

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def cursor(self):
        cursor = FakeCursor(self.sink)
        if self.rows is not None:
            cursor.fetchall = lambda: self.rows
        return cursor


def test_config_requires_opt_in_and_uses_process360_credentials(monkeypatch):
    monkeypatch.setenv("CONVERSATION_STORE", "postgres")
    monkeypatch.setenv("CONVERSATION_PG_HOST", "172.16.5.181")
    monkeypatch.setenv("CONVERSATION_PG_PORT", "32444")
    monkeypatch.setenv("CONVERSATION_PG_DATABASE", "ywln_gov")
    monkeypatch.setenv("CONVERSATION_PG_USER", "postgres")
    monkeypatch.setenv("CONVERSATION_PG_PASSWORD", "secret")
    monkeypatch.setenv("CONVERSATION_PG_SCHEMA", "ded_public")
    cfg = conversation_pg.config()
    assert cfg is not None
    assert (cfg.host, cfg.port, cfg.database, cfg.schema) == ("172.16.5.181", 32444, "ywln_gov", "ded_public")
    monkeypatch.setenv("CONVERSATION_STORE", "")
    monkeypatch.delenv("CONVERSATION_PG_HOST")
    monkeypatch.setenv("PROCESS360_PG_HOST", "172.16.5.181")
    monkeypatch.setenv("PROCESS360_PG_DATABASE", "ywln_gov")
    monkeypatch.setenv("PROCESS360_PG_SCHEMA", "ded_public")
    assert conversation_pg.config() is None  # still requires CONVERSATION_STORE=postgres


def test_upsert_writes_jsonb_payload(monkeypatch):
    monkeypatch.setenv("CONVERSATION_STORE", "postgres")
    monkeypatch.setenv("CONVERSATION_PG_HOST", "h")
    monkeypatch.setenv("CONVERSATION_PG_DATABASE", "d")
    monkeypatch.setenv("CONVERSATION_PG_USER", "u")
    monkeypatch.setenv("CONVERSATION_PG_PASSWORD", "p")
    monkeypatch.setenv("CONVERSATION_PG_SCHEMA", "ded_public")
    sink = []
    monkeypatch.setattr(conversation_pg, "_connect", lambda cfg: FakeConn(sink))
    assert conversation_pg.upsert("workbench", "c1", {"title": "t", "messages": []}, title="t")
    sql, params = sink[0]
    assert "bi_agent_conversations" in sql and "ON CONFLICT" in sql
    assert params[0] == "workbench" and params[1] == "c1"
    assert json.loads(params[3])["title"] == "t"


def test_restore_writes_missing_and_keeps_newer_local_file(monkeypatch, tmp_path):
    monkeypatch.setenv("CONVERSATION_STORE", "postgres")
    monkeypatch.setenv("CONVERSATION_PG_HOST", "h")
    monkeypatch.setenv("CONVERSATION_PG_SCHEMA", "ded_public")
    root = tmp_path / "dataset" / "conversations"
    root.mkdir(parents=True)
    old = root / "old.json"
    old.write_text(json.dumps({"id": "old", "title": "local"}))
    newer = datetime.now(timezone.utc)
    older = newer - timedelta(hours=1)
    rows = [
        ("workbench", "old", {"id": "old", "title": "pg-old"}, older),
        ("workbench", "new", {"id": "new", "title": "pg-new"}, newer),
        ("analysis360", "a360", {"id": "a360", "title": "360"}, newer),
    ]
    monkeypatch.setattr(conversation_pg, "_connect", lambda cfg: FakeConn([], rows=rows))
    restored = conversation_pg.restore(str(tmp_path))
    assert restored["workbench"] == 1 and restored["analysis360"] == 1
    assert json.loads(old.read_text())["title"] == "local"
    assert json.loads((root / "new.json").read_text())["title"] == "pg-new"
    assert (tmp_path / "dataset" / "analysis360-history" / "a360.json").is_file()


def test_file_store_save_also_mirrors(monkeypatch, tmp_path):
    calls = []
    monkeypatch.setattr(conversation_pg, "upsert", lambda *a, **k: calls.append((a, k)) or True)
    store = ConversationStore(str(tmp_path))
    saved = store.save(mode="data", title="镜像", messages=[{"role": "user", "content": "hi"}])
    assert calls and calls[0][0][0] == "workbench"
    assert calls[0][0][1] == saved["id"]
