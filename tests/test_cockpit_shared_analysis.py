"""The shared tool contract must be exercised through the customer entry."""
import json
from contextlib import nullcontext
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from bi_agent.web import app as web
from open_claude.agent_def import AgentDef, get_agent_def_registry


@pytest.fixture
def client(tmp_path, monkeypatch, cockpit_sessions):
    from bi_agent.ontology.store import OntologyStore

    monkeypatch.setitem(get_agent_def_registry()._defs, "bi-analyst", AgentDef(
        "bi-analyst", tools=[
            "Ontology-SemanticQuery", "Ontology-EntityDescribe", "Ontology-RelationQuery",
            "Ontology-MetricQuery", "Ontology-FactQuery", "MetricCalculation", "AskUser", "TableGenerate",
        ],
    ))
    monkeypatch.setattr(web.OntologyStore, "from_xlsx", lambda path: OntologyStore())
    web.configure(str(tmp_path), str(tmp_path), str(tmp_path))
    return TestClient(web.app, headers=cockpit_sessions[2])


def test_cockpit_uses_shared_tools_and_its_bound_ontology(client, monkeypatch):
    from open_claude.tools import get_filtered_tool_schemas

    def turn(session, message, visible):
        from bi_agent import mal_account
        assert mal_account.outgoing() == {"X-User-Account": "364"}
        assert session.agent_def.name == "bi-analyst"
        assert "储能经营分析" in session.system_prompt
        assert "Ontology-MetricQuery" in session.allowed_tools
        assert not any(name.startswith("G360") for name in session.allowed_tools)
        assert not any(tool["name"].startswith("G360") for tool in get_filtered_tool_schemas())
        metric = session._tool_executors["MetricCalculation"]({"metric": "C01"}, "")
        assert "战略客户未签单商机" in metric and "T011" in metric
        assert session._extract_entities(metric, "MetricCalculation")[0]["repository_id"] == "cockpit-360"
        bounds = session._tool_executors["Ontology-FactQuery"]({"sql": "SELECT 1"}, "")
        assert "Error" in bounds
        assert [item["step"] for item in session._sop_for_tool("Ontology-MetricQuery")] == [3, 4]
        session.messages = [{"role": "user", "content": message}]
        yield {"type": "done"}

    monkeypatch.setattr(web.WebSession, "generate_turn", turn)
    response = client.post("/api/analysis360/chat", json={
        "message": "2025年战略客户有多少未签单商机？", "session_id": "shared", "analysis360_direct": True,
    })
    assert response.status_code == 200
    assert "cockpit_revision" in response.text
    saved = client.get("/api/analysis360/history/shared").json()
    assert "战略客户" in json.dumps(saved["messages"], ensure_ascii=False)
    other = client.get("/api/analysis360/history/shared", headers={"X-User-Account": "365"})
    assert other.status_code == 404


def test_registered_graph_uses_cockpit_identity_and_ontology(client):
    route = "/api/analysis360/ontology/subgraph"
    request = {"session_id": "shared", "code": "RK-GD01", "strategy": "expand", "repository_id": "cockpit-360"}
    denied = client.post(route, json=request, headers={"X-User-Account": "invalid"})
    assert denied.status_code == 400
    graph = client.post(route, json=request).json()
    assert graph["anchor"]["code"] == "RK-GD01"
    assert graph["links"] and graph["strategy"] == "expand"
    assert client.post(route, json=dict(request, repository_id="other")).status_code == 409


def test_retired_tool_history_keeps_its_messages_and_resumes_a_saved_choice(client, cockpit_sessions, monkeypatch):
    from bi_agent.analysis360.source import RegisteredAnalysisSource

    store, owner, _ = cockpit_sessions
    run = RegisteredAnalysisSource()
    run.resolve_scope({"anchor_codes": ["C01"], "year": "2025"})
    old_snapshot = run.snapshot()
    old_snapshot["evidence"] = {"E001": {
        "id": "E001", "queryIndex": "T011", "quality": "ok",
        "parameters": {"start_date": "2025-01-01", "end_exclusive": "2026-01-01"},
        "rows": [{"数值": 3}],
    }}
    old_snapshot["seq"] = 1
    messages = [
        {"role": "user", "content": "历史问题"},
        {"role": "assistant", "content": [
            {"type": "tool_use", "id": "old-query", "name": "G360ExecuteQuery", "input": {"query_index": "T011"}},
        ]},
        {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "old-query", "content": "3"}]},
        {"role": "assistant", "content": [
            {"type": "tool_use", "id": "ask-1", "name": "AskUser", "input": {"question": "继续核查？"}},
        ]},
    ]
    with store.locked(owner, "old-session") as connection:
        revision = store.checkpoint(connection, owner, "old-session", "历史问题", {
            "run": old_snapshot, "messages": messages, "pending_choice": {
                "tool_use_id": "ask-1", "question": "继续核查？", "options": [{"id": "yes", "label": "继续"}],
            },
        })
    store.save_turns(owner, "old-session", revision, [{
        "id": "legacy", "user": "历史问题",
        "assistant": {"tools": [{"id": "old-query", "name": "G360ExecuteQuery", "output": "3"}]},
    }])

    def resume(session, ids, labels):
        assert ids == ["yes"] and session.messages == messages
        assert session.pending_tool_use_id == "ask-1"
        source = session.registered_source
        assert source.evidence_in_scope(source.evidence["E001"])
        assert "G360ExecuteQuery" not in session.allowed_tools
        yield {"type": "done"}

    monkeypatch.setattr(web.WebSession, "continue_with_choice", resume)
    history = client.get("/api/analysis360/history/old-session").json()
    assert history["turns"][0]["assistant"]["tools"][0]["name"] == "G360ExecuteQuery"
    assert "cockpit_revision" in client.post("/api/analysis360/choice", json={
        "session_id": "old-session", "choice_ids": ["yes"], "choice_labels": ["继续"],
    }).text


def test_chat_stream_uses_shared_sop_queries_and_table_then_resumes(client, monkeypatch):
    from bi_agent.analysis360.source import RegisteredAnalysisSource

    class Database:
        config = SimpleNamespace(schema="ded_public")

        def snapshot(self):
            return nullcontext(self)

        def run(self, sql, params, max_rows):
            assert "DATE '2025-01-01'" in sql and "DATE '2026-01-01'" in sql
            return SimpleNamespace(columns=["商机数"], rows=[{"商机数": 3}], truncated=False)

    monkeypatch.setattr(RegisteredAnalysisSource, "database", lambda self: Database())
    queued = iter([
        ("Ontology-SemanticQuery", {"query": "C01", "analysis_scope": {"year": "2025"}}),
        ("Ontology-MetricQuery", {"metric_codes": ["C01"], "query_index": "T011"}),
        ("TableGenerate", {"title": "未签单商机", "columns": [{"key": "count", "label": "商机数"}], "rows": [[3]]}),
        None,
    ])

    def stream(messages, system_prompt, allowed_tools, **kwargs):
        assert "储能经营分析" in system_prompt
        call = next(queued)
        if call:
            name, params = call
            assert name in allowed_tools
            yield {"type": "tool_use_start", "id": name, "name": name}
            yield {"type": "tool_use_end", "id": name, "name": name, "input": params}
            yield {"type": "message_end", "stop_reason": "tool_use", "usage": {}}
        else:
            yield {"type": "text_delta", "text": "2025 年有 3 条未签单商机。"}
            yield {"type": "message_end", "stop_reason": "end_turn", "usage": {}}

    monkeypatch.setattr("bi_agent.web.session.stream_message", stream)
    path = "/api/analysis360/chat"
    payload = {"message": "2025年战略客户未签单商机数", "session_id": "shared-tools", "analysis360_direct": True}
    response = client.post(path, json=payload)
    events = [json.loads(line[6:]) for line in response.text.splitlines() if line.startswith("data: ")]
    assert [e["name"] for e in events if e["type"] == "tool_result"] == [
        "Ontology-SemanticQuery", "Ontology-MetricQuery", "TableGenerate",
    ]
    assert {1, 2, 3, 4, 6} <= {e["step"] for e in events if e["type"] == "sop_progress"}
    assert any(e.get("table") for e in events if e["type"] == "tool_result")
    assert any(e.get("cockpit_revision") == 1 for e in events)

    def resume(session, message, visible):
        assert session.registered_source.scope["period"]["start"] == "2025-01-01"
        assert session.registered_source.evidence["E001"]["rows"] == [{"商机数": 3}]
        assert any("Ontology-MetricQuery" in json.dumps(m) for m in session.messages)
        yield {"type": "done"}

    monkeypatch.setattr(web.WebSession, "generate_turn", resume)
    assert 'cockpit_revision' in client.post(path, json={**payload, "message": "继续"}).text
