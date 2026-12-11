"""Conversation PG mirror: config, upsert SQL, restore and file-store hooks."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import json
from pathlib import Path

import pytest

from bi_agent.web import conversation_pg
from bi_agent.web.conversations import ConversationStore


ENVIRONMENT_MARKERS = conversation_pg.ENVIRONMENT_VARIABLES


@pytest.fixture(autouse=True)
def _clean_mirror_state(monkeypatch):
    """Each test starts with a closed breaker and no inherited deployment markers."""
    for name in ENVIRONMENT_MARKERS + ("CONVERSATION_STORE", "CONVERSATION_PG_HOST", "CONVERSATION_PG_PORT",
                                       "CONVERSATION_PG_DATABASE", "CONVERSATION_PG_USER",
                                       "CONVERSATION_PG_PASSWORD", "CONVERSATION_PG_SCHEMA",
                                       "CONVERSATION_PG_CONNECT_TIMEOUT", "PROCESS360_PG_HOST",
                                       "PROCESS360_PG_PORT", "PROCESS360_PG_DATABASE", "PROCESS360_PG_USER",
                                       "PROCESS360_PG_PASSWORD", "PROCESS360_PG_SCHEMA",
                                       "WORKBENCH_PG_HOST", "WORKBENCH_PG_PORT", "WORKBENCH_PG_DATABASE",
                                       "WORKBENCH_PG_USER", "WORKBENCH_PG_PASSWORD", "WORKBENCH_PG_SCHEMA"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(conversation_pg, "_failure_until", 0.0)
    yield
    monkeypatch.setattr(conversation_pg, "_failure_until", 0.0)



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


def test_builtin_config_is_available_without_the_marker_but_honours_off(monkeypatch):
    for name in ("CONVERSATION_PG_HOST", "PROCESS360_PG_HOST", "WORKBENCH_PG_HOST"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("CONVERSATION_STORE", "")
    cfg = conversation_pg.builtin_config()
    assert cfg is not None
    assert (cfg.host, cfg.port, cfg.database, cfg.schema) == ("172.16.5.181", 32444, "ywln_gov", "public")
    monkeypatch.setenv("CONVERSATION_STORE", "off")
    assert conversation_pg.builtin_config() is None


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
    assert "stored.payload->>'archived_at' IS NULL" in sql


def test_archive_preserves_the_existing_mirror_payload(monkeypatch):
    monkeypatch.setenv("CONVERSATION_STORE", "postgres")
    monkeypatch.setenv("CONVERSATION_PG_HOST", "h")
    calls = []
    monkeypatch.setattr(conversation_pg, "_connect", lambda cfg: FakeConn(calls))
    payload = {"title": "历史", "turns": [{"user": "原问题"}], "archived_at": "2026-12-07T09:00:00+08:00"}
    assert conversation_pg.archive("analysis360", "a360-1", payload)
    sql, params = calls[0]
    assert "jsonb_set(stored.payload, '{archived_at}'" in sql
    assert "stored.payload->>'archived_at' IS NULL" in sql
    assert json.loads(params[3]) == payload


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


def test_restore_applies_archive_marker_without_overwriting_a_newer_local_snapshot(monkeypatch, tmp_path):
    monkeypatch.setenv("CONVERSATION_STORE", "postgres")
    monkeypatch.setenv("CONVERSATION_PG_HOST", "h")
    newer = datetime.now(timezone.utc)
    marker = (newer - timedelta(hours=1)).isoformat()
    root = tmp_path / "dataset" / "conversations"
    root.mkdir(parents=True)
    cid = "deadbeef"
    local = {"id": cid, "messages": [{"role": "user", "content": "较新的本地记录"}]}
    (root / f"{cid}.json").write_text(json.dumps(local))
    remote = {"id": cid, "messages": [{"role": "user", "content": "旧记录"}], "archived_at": marker}
    rows = [("workbench", cid, remote, newer - timedelta(hours=1))]
    monkeypatch.setattr(conversation_pg, "_connect", lambda cfg: FakeConn([], rows=rows))
    assert conversation_pg.restore(tmp_path)["workbench"] == 1
    assert json.loads((root / f"{cid}.json").read_text()) == {**local, "archived_at": marker}
    assert ConversationStore(str(tmp_path)).list() == []


class CountingCursor:
    def __init__(self, value):
        self.value = value
        self.sql = ""

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def execute(self, sql, params=None):
        self.sql = sql

    def fetchone(self):
        return (self.value,)


class CountingConn:
    def __init__(self, value):
        self.value = value

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def cursor(self):
        return CountingCursor(self.value)


def test_builtin_target_activates_in_pdt_without_any_env(monkeypatch):
    """pdt cannot set env, so the mirror target has to come from the code."""
    monkeypatch.setenv("ONTOLOGY_BASE_URL", "http://pdt-dev.eimos.com/api/gateway2/ontology")
    cfg = conversation_pg.config()
    assert cfg is not None
    assert (cfg.host, cfg.port, cfg.database, cfg.schema, cfg.user) == (
        conversation_pg.DEFAULT_HOST,
        conversation_pg.DEFAULT_PORT,
        conversation_pg.DEFAULT_DATABASE,
        conversation_pg.DEFAULT_SCHEMA,
        conversation_pg.DEFAULT_USER,
    )
    assert cfg.connect_timeout == conversation_pg.DEFAULT_CONNECT_TIMEOUT


def test_builtin_target_stays_off_for_a_customer_environment(monkeypatch):
    """Another deployment's conversations must not be copied into the shared 181."""
    monkeypatch.setenv("ONTOLOGY_BASE_URL", "https://crm.customer.example/api/gateway2/ontology")
    assert conversation_pg.config() is None
    assert conversation_pg.upsert("workbench", "c1", {"title": "t"}) is False


def test_off_switch_disables_the_builtin_target(monkeypatch):
    monkeypatch.setenv("ONTOLOGY_BASE_URL", "http://pdt-dev.eimos.com/api/gateway2/ontology")
    monkeypatch.setenv("CONVERSATION_STORE", "off")
    assert conversation_pg.config() is None


def test_environment_still_overrides_the_builtin_target(monkeypatch):
    monkeypatch.setenv("ONTOLOGY_BASE_URL", "http://pdt-dev.eimos.com/api/gateway2/ontology")
    monkeypatch.setenv("CONVERSATION_STORE", "postgres")
    monkeypatch.setenv("CONVERSATION_PG_HOST", "localhost")
    monkeypatch.setenv("CONVERSATION_PG_DATABASE", "other")
    cfg = conversation_pg.config()
    assert cfg is not None
    assert (cfg.host, cfg.database) == ("localhost", "other")


def test_failed_upsert_opens_the_breaker_and_skips_later_saves(monkeypatch):
    monkeypatch.setenv("ONTOLOGY_BASE_URL", "http://pdt-dev.eimos.com/api/gateway2/ontology")
    attempts = []

    def boom(cfg):
        attempts.append(cfg)
        raise OSError("unreachable")

    monkeypatch.setattr(conversation_pg, "_connect", boom)
    assert conversation_pg.upsert("workbench", "c1", {"title": "t"}) is False
    assert conversation_pg.upsert("workbench", "c2", {"title": "t"}) is False
    assert len(attempts) == 1  # the second save did not pay another connect timeout
    status = conversation_pg.status()
    assert status["circuit_open"] is True
    assert status["last_result"] is False
    assert "unreachable" in status["last_error"]
    assert status["source"] == "builtin"
    assert status["target"] == f"{conversation_pg.DEFAULT_HOST}:{conversation_pg.DEFAULT_PORT}/{conversation_pg.DEFAULT_DATABASE}"


def test_count_reports_the_rows_actually_stored(monkeypatch):
    monkeypatch.setenv("ONTOLOGY_BASE_URL", "http://pdt-dev.eimos.com/api/gateway2/ontology")
    monkeypatch.setattr(conversation_pg, "_connect", lambda cfg: CountingConn(7))
    assert conversation_pg.count() == 7
    assert conversation_pg.status()["last_result"] is True


def test_status_is_off_when_the_mirror_is_disabled(monkeypatch):
    monkeypatch.setenv("ONTOLOGY_BASE_URL", "https://crm.customer.example/api/x360")
    status = conversation_pg.status()
    assert status["enabled"] is False and status["source"] == "off"
    assert status["target"] == "" and status["table"] == ""
    assert conversation_pg.count() is None


def test_mirror_schema_does_not_inherit_the_business_schema(monkeypatch):
    """The mirror table lives in public; a business schema must not redirect it."""
    monkeypatch.setenv("CONVERSATION_STORE", "postgres")
    monkeypatch.setenv("CONVERSATION_PG_HOST", "h")
    monkeypatch.setenv("PROCESS360_PG_SCHEMA", "ded_public")
    monkeypatch.setenv("WORKBENCH_PG_SCHEMA", "ywln_crm")
    cfg = conversation_pg.config()
    assert cfg is not None
    assert cfg.schema == "public"


def test_builtin_target_uses_the_public_schema(monkeypatch):
    monkeypatch.setenv("ONTOLOGY_BASE_URL", "http://pdt-dev.eimos.com/api/gateway2/ontology")
    monkeypatch.setenv("PROCESS360_PG_SCHEMA", "ded_public")
    cfg = conversation_pg.config()
    assert cfg is not None
    assert cfg.schema == "public"
