"""360 conversation history survives a refresh/process restart (customer-safe)."""
from pathlib import Path
import json

import pytest
from fastapi.testclient import TestClient

from bi_agent.web import app as web

ROOT = Path(__file__).resolve().parents[1]


def test_cockpit_history_requires_verified_login_even_with_user_headers(monkeypatch):
    monkeypatch.setenv("COCKPIT_SESSION_GATEWAY_SECRET", "test-only-gateway-secret")
    client = TestClient(web.app)
    assert client.get("/api/analysis360/history").status_code == 401
    forged = {"X-User-Id": "alice", "X-Tenant-Id": "test", "X-Cockpit-Identity-Key": "wrong"}
    assert client.get("/api/analysis360/history", headers=forged).status_code == 401
    assert client.post("/api/analysis360/chat", json={
        "session_id": "a360-test", "message": "风险", "analysis360_direct": True,
    }).status_code == 401
    assert client.post("/api/analysis360/history/a360-test/archive", headers=forged).status_code == 401


def test_analysis360_history_round_trip(tmp_path, monkeypatch, cockpit_sessions):
    monkeypatch.setattr(web.STATE, "cwd", str(tmp_path))
    store, owner, headers = cockpit_sessions
    client = TestClient(web.app, headers=headers)
    turns = [{"id": "turn-1", "user": "商机覆盖风险", "assistant": {"text": "结论", "tools": []}}]
    with store.locked(owner, "a360-test") as connection:
        revision = store.checkpoint(connection, owner, "a360-test", "商机覆盖风险", {"messages": []})
    payload = {"session_id": "a360-test", "revision": revision, "turns": turns}
    saved = client.post("/api/analysis360/history", json=payload)
    assert saved.status_code == 200
    assert saved.json()["id"] == "a360-test"

    listed = client.get("/api/analysis360/history")
    assert listed.status_code == 200
    items = listed.json()["conversations"]
    assert any(item["id"] == "a360-test" and item["title"] == "商机覆盖风险" for item in items)

    record = client.get("/api/analysis360/history/a360-test")
    assert record.status_code == 200
    assert record.json()["turns"][0]["user"] == "商机覆盖风险"
    assert not (tmp_path / "dataset" / "analysis360-history").exists()
    for other in ({**headers, "X-User-Id": "bob"}, {**headers, "X-Tenant-Id": "beta"}):
        stranger = TestClient(web.app, headers=other)
        assert stranger.get("/api/analysis360/history").json()["conversations"] == []
        assert stranger.get("/api/analysis360/history/a360-test").status_code == 404
        assert stranger.post("/api/analysis360/history/a360-test/archive").status_code == 404
        assert stranger.post("/api/analysis360/history", json=payload).status_code == 409
    with store.locked(owner, "a360-test") as connection:
        assert store.checkpoint(connection, owner, "a360-test", "商机覆盖风险", {}) == revision + 1
    assert client.post("/api/analysis360/history", json=payload).status_code == 409


def test_analysis360_history_rejects_bad_ids_and_missing_records(tmp_path, monkeypatch, cockpit_sessions):
    monkeypatch.setattr(web.STATE, "cwd", str(tmp_path))
    client = TestClient(web.app, headers=cockpit_sessions[2])
    assert client.get("/api/analysis360/history/a360-missing").status_code == 404
    assert client.post("/api/analysis360/history",
                       json={"session_id": "../escape", "revision": 1, "turns": []}).status_code == 400


def test_cockpit_imports_only_assigned_history_and_keeps_the_original(tmp_path, monkeypatch, cockpit_sessions):
    store, owner, headers = cockpit_sessions
    monkeypatch.setattr(web.STATE, "cwd", str(tmp_path))
    legacy = tmp_path / "dataset" / "analysis360-history"
    legacy.mkdir(parents=True)
    filename = legacy / "old-session.json"
    source = json.dumps({"title": "旧会话", "turns": [{"user": "旧问题", "assistant": {"text": "旧答案"}}]})
    filename.write_text(source)
    client = TestClient(web.app, headers=headers)
    assert client.get("/api/analysis360/history/old-session").status_code == 404
    mapping = tmp_path / "owners.json"
    mapping.write_text(json.dumps({"old-session": {"tenant_id": owner.tenant_id, "user_id": owner.user_id}}))
    monkeypatch.setenv("COCKPIT_LEGACY_OWNER_MAP", str(mapping))
    assert client.get("/api/analysis360/history/old-session", headers={"X-User-Id": "bob"}).status_code == 404
    assert client.get("/api/analysis360/history/old-session").json()["turns"][0]["user"] == "旧问题"
    assert store.get(owner, "old-session")["revision"] == 0
    assert filename.read_text() == source


def test_cockpit_can_import_an_assigned_pg_mirror_without_rewriting_it(tmp_path, monkeypatch, cockpit_sessions):
    from bi_agent.web import conversation_pg

    store, owner, headers = cockpit_sessions
    if not hasattr(store, "config"):
        pytest.skip("requires isolated PostgreSQL")
    monkeypatch.setattr(web.STATE, "cwd", str(tmp_path))
    archive = {"title": "旧 PG 历史", "turns": [{"user": "旧问题"}], "updated": "2026-12-11T00:00:00+08:00"}
    conversation_pg.ensure_table(store.config)
    table = f'"{store.config.schema}".bi_agent_conversations'
    with conversation_pg._connect(store.config) as connection:
        connection.execute(f"INSERT INTO {table} (kind, id, payload) VALUES ('analysis360', %s, %s::jsonb)",
                           ("old-mirror", json.dumps(archive)))
    mapping = tmp_path / "owners.json"
    mapping.write_text(json.dumps({"old-mirror": {"tenant_id": owner.tenant_id, "user_id": owner.user_id}}))
    monkeypatch.setenv("COCKPIT_LEGACY_OWNER_MAP", str(mapping))
    request = TestClient(web.app, headers=headers).get("/api/analysis360/history/old-mirror")
    assert request.status_code == 200, request.text
    assert request.json()["turns"] == archive["turns"]
    with conversation_pg._connect(store.config) as connection:
        assert connection.execute(f"SELECT payload FROM {table} WHERE id = %s", ("old-mirror",)).fetchone()[0] == archive
