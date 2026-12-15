"""360 conversation history survives a refresh/process restart (customer-safe)."""
from pathlib import Path
import json

import pytest
from fastapi.testclient import TestClient

from bi_agent.web import app as web

ROOT = Path(__file__).resolve().parents[1]


def test_cockpit_history_requires_account_even_with_old_headers(monkeypatch):
    monkeypatch.setenv("COCKPIT_SESSION_GATEWAY_SECRET", "test-only-gateway-secret")
    client = TestClient(web.app)
    assert client.get("/api/analysis360/history").status_code == 400
    forged = {"X-User-Id": "alice", "X-Tenant-Id": "test", "X-Cockpit-Identity-Key": "test-only-gateway-secret"}
    assert client.get("/api/analysis360/history", headers=forged).status_code == 400
    assert client.post("/api/analysis360/chat", json={
        "session_id": "a360-test", "message": "风险", "analysis360_direct": True,
    }).status_code == 400
    assert client.post("/api/analysis360/history/a360-test/archive", headers=forged).status_code == 400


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
    for other in ({"X-User-Account": "365"}, {"X-User-Account": "0364"}):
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
    assert client.get("/api/analysis360/history/old-session", headers={"X-User-Account": "365"}).status_code == 404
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


def test_one_mal_account_owns_history_even_with_stale_gateway_user(cockpit_sessions):
    store, owner, headers = cockpit_sessions
    with store.locked(owner, "same") as conn:
        store.checkpoint(conn, owner, "same", "原用户", {})
    old = {"X-User-Id": "old-user", "X-Cockpit-Identity-Key": "obsolete"}
    client = TestClient(web.app, headers={**headers, **old})
    path = "/api/analysis360/history/same"
    assert client.get(path).json()["title"] == "原用户"
    assert client.get(path, headers={"X-User-Id": "someone-else"}).status_code == 200
    assert client.get(path, headers={"X-User-Account": "365"}).status_code == 404
    assert client.get(path, headers={"X-User-Account": "395"}).status_code == 404
    assert TestClient(web.app).get(path + "?userAccount=364").status_code == 400


def test_tenant_scope_is_fixed_or_verified_by_the_common_gateway(monkeypatch, cockpit_sessions):
    from bi_agent.web.cockpit_sessions import CockpitOwner

    store, _, headers = cockpit_sessions
    owner = CockpitOwner("alpha", "mal:364")
    with store.locked(owner, "same") as conn:
        store.checkpoint(conn, owner, "same", "甲", {})
    client = TestClient(web.app, headers=headers)
    path = "/api/analysis360/history/same"
    assert client.get(path, headers={"X-Tenant-Id": "alpha"}).status_code == 401
    monkeypatch.setenv("COCKPIT_TENANT_ID", "alpha")
    assert client.get(path).json()["title"] == "甲"
    assert client.get(path, headers={"X-Tenant-Id": "beta"}).status_code == 403
    monkeypatch.delenv("COCKPIT_TENANT_ID")
    monkeypatch.setenv("MAL_ACCOUNT_GATEWAY_SECRET", "test-common")
    assert client.get(path).status_code == 401
    assert client.get(path, headers={"X-MAL-Gateway-Key": "wrong"}).status_code == 401
    proof = {"X-MAL-Gateway-Key": "test-common", "X-Tenant-Id": "alpha"}
    assert client.get(path, headers=proof).status_code == 200
    assert client.get(path, headers={**proof, "X-Tenant-Id": "beta"}).status_code == 404


def test_legacy_pg_alias_is_explicit_unique_and_does_not_move_rows(tmp_path, monkeypatch, cockpit_sessions):
    from bi_agent.web.cockpit_sessions import CockpitOwner

    store, owner, headers = cockpit_sessions
    old = CockpitOwner("default", "364")
    for target, sid in ((old, "old"), (old, "overlap"), (owner, "overlap")):
        with store.locked(target, sid) as conn:
            store.checkpoint(conn, target, sid, target.user_id, {})
    client = TestClient(web.app, headers=headers)
    path = "/api/analysis360/history"
    assert client.get(path + "/old").status_code == 404
    aliases = tmp_path / "accounts.json"
    aliases.write_text(json.dumps({"default": {"364": "364"}}))
    monkeypatch.setenv("COCKPIT_LEGACY_ACCOUNT_MAP", str(aliases))
    assert client.get(path + "/old").json()["title"] == "364"
    assert client.get(path + "/old", headers={"X-User-Account": "365"}).status_code == 404
    assert client.get(path + "/overlap").json()["title"] == owner.user_id
    assert sorted(row["id"] for row in client.get(path).json()["conversations"]) == ["old", "overlap"]
    assert client.post(path + "/overlap/archive").status_code == 200
    assert client.get(path + "/overlap").status_code == 404
    assert [row["id"] for row in client.get(path).json()["conversations"]] == ["old"]
    assert client.post(path, json={"session_id": "old", "revision": 1, "turns": [{"user": "续聊"}]}).status_code == 200
    assert store.get(old, "old")["turns"] == [{"user": "续聊"}]
    assert store.get(owner, "old") is None
    for invalid in ({"364": "364", "365": "364"}, {"365": "mal:364"}, {"365": []}):
        aliases.write_text(json.dumps({"default": invalid}))
        assert client.get(path).status_code == 503


def test_handoff_preview_and_both_chat_routes_require_the_creator(monkeypatch, cockpit_sessions):
    monkeypatch.setenv("MAL_ACCOUNT_GATEWAY_SECRET", "test-common")
    headers = {**cockpit_sessions[2], "X-MAL-Gateway-Key": "test-common", "X-Tenant-Id": "alpha"}
    client = TestClient(web.app, headers=headers)
    path = "/api/analysis360/handoff"
    payload = {"kind": "risk", "clause": {"code": "risk-one"}}
    created = client.post(path, json=payload).json()["id"]
    assert client.get(path + "/" + created).status_code == 200
    for other in ({"X-User-Account": "365"}, {"X-Tenant-Id": "beta"}):
        assert client.get(path + "/" + created, headers=other).status_code == 404
        for route in ("/api/analysis360/chat", "/api/chat"):
            response = client.post(route, headers=other, json={
                "message": "深度分析", "session_id": "same", "analysis360_handoff": created,
            })
            assert response.status_code == 400 and "交接已失效" in response.json()["detail"]
