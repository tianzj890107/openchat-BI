import json

import pytest
from fastapi.testclient import TestClient

from bi_agent.web import app as web, conversation_pg
from bi_agent.web.conversations import ConversationStore
from bi_agent.web.customer import CustomerSurface


@pytest.fixture
def history(tmp_path, monkeypatch):
    monkeypatch.setenv("CONVERSATION_STORE", "off")
    store = ConversationStore(str(tmp_path))
    monkeypatch.setattr(web.STATE, "conversation_store", store)
    monkeypatch.setattr(web.STATE, "cwd", str(tmp_path))
    return store


def test_workbench_archive_keeps_transcript_and_excludes_it_after_reopen(history):
    messages = [{"role": "user", "content": "客户风险"}]
    saved = history.save(mode="data", title="客户风险", messages=messages)
    cid = saved["id"]
    before = json.loads(history._path(cid).read_text())
    client = TestClient(web.app)
    endpoint = f"/api/conversations/{cid}/archive"
    assert client.post(endpoint).status_code == 200
    assert client.post(endpoint).status_code == 200
    after = json.loads(history._path(cid).read_text())
    assert after.pop("archived_at")
    assert after == before
    assert history.list() == []
    assert not history.trash_listing()["trash"]
    assert ConversationStore(str(history.root.parent.parent)).list() == []
    assert client.get(f"/api/conversations/{cid}/record").status_code == 404
    assert client.post("/api/conversations/save", json={"cid": cid, "mode": "data"}).status_code == 409


def test_customer_archive_keeps_turns_and_blocks_stale_save(history, cockpit_sessions):
    store, owner, headers = cockpit_sessions
    client = TestClient(CustomerSurface(web.app), headers=headers)
    with store.locked(owner, "a360-archive") as connection:
        revision = store.checkpoint(connection, owner, "a360-archive", "客户风险", {})
    value = {"session_id": "a360-archive", "revision": revision, "turns": [{"user": "问题"}]}
    assert client.post("/api/analysis360/history", json=value).status_code == 200
    before = store.get(owner, "a360-archive")
    endpoint = "/api/analysis360/history/a360-archive"
    assert client.post(f"{endpoint}/archive").status_code == 200
    assert client.post(f"{endpoint}/archive").status_code == 200
    after = store.get(owner, "a360-archive")
    assert after["archived_at"]
    after["archived_at"] = None
    assert after == before
    assert client.get(endpoint).status_code == 404
    assert client.get("/api/analysis360/history").json() == {"conversations": []}
    assert client.post("/api/analysis360/history", json=value).status_code == 409


def test_mirror_failure_keeps_workbench_entry_visible(history, monkeypatch):
    saved = history.save(mode="data", title="客户风险", messages=[{"role": "user", "content": "客户风险"}])
    cid = saved["id"]
    records = []
    monkeypatch.setattr(conversation_pg, "archive", lambda *args, **kwargs: records.append(args) or False)
    response = TestClient(web.app).post(f"/api/conversations/{cid}/archive")
    assert response.status_code == 503
    assert history.list()[0]["id"] == cid
    assert "archived_at" not in json.loads(history._path(cid).read_text())
    assert records[0][:2] == ("workbench", cid)
    assert records[0][2]["archived_at"]


def test_history_does_not_expose_delete_routes():
    assert not [route.path for route in web.app.routes
                if "DELETE" in (getattr(route, "methods", None) or ())
                and route.path.startswith(("/api/conversations", "/api/analysis360/history"))]
