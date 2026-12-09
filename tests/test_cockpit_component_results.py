"""Contract and optional integration tests for the frontend component reader."""
import json
import os
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from bi_agent.cockpit import component_results
from bi_agent.cockpit.router import build_cockpit_router
from bi_agent.web import conversation_pg
from scripts.seed_cockpit_component_results import load_publications

API = "/api/cockpit/ai-components/query"
PUBLICATIONS = load_publications()


@pytest.fixture
def client(tmp_path):
    def unexpected_analysis(*args, **kwargs):
        pytest.fail("a component query must never start analysis")

    app = FastAPI()
    app.include_router(build_cockpit_router(
        lambda: str(tmp_path), runner=unexpected_analysis, main_runner=unexpected_analysis,
    ))
    return TestClient(app)


def test_fixture_covers_the_documented_component_contract():
    cases = PUBLICATIONS
    assert len(cases) == len({case.request.scope_key() for case in cases}) == 20
    assert len({case.request.cardId for case in cases}) == 10
    assert {case.request.componentType for case in cases} == {
        "ai-risk-cards", "ai-summary-card", "ai-risk-insight-cards", "ai-risk-analysis-cards",
    }
    assert {case.request.viewpoint.value for case in cases} == {"总裁视角", "产品部视角"}
    strategic = [case for case in cases if case.code == 0]
    assert len(strategic) == 2
    for case in strategic:
        rows = case.data["datasets"]["table"]["rows"]
        assert [row["客户"] for row in rows] == [f"S{number}" for number in range(1, 21)]
        assert len(rows[0]["商机列表"]) == 3
    assert any(case.data.get("title") == "AI 分析 · 有效商机覆盖率" for case in cases)


def test_scope_uses_filter_values_and_excludes_display_metadata():
    order = next(case for case in PUBLICATIONS if case.request.node and case.request.node.nodeName == "订单")
    original = order.request.model_dump(mode="json")
    original["filters"].append({
        "identifierCode": "department",
        "operator": {"code": "EQ", "type": "STRING"},
        "valueType": "ABSOLUTE",
        "value": "AIDC",
    })
    before = component_results.ComponentRequest.model_validate(original).scope_key()
    original["description"] = "新的卡片显示标题"
    original["viewpoint"]["label"] = "新视角标签"
    original["node"]["nodeName"] = "新的节点显示名"
    original["filters"].reverse()
    assert component_results.ComponentRequest.model_validate(original).scope_key() == before
    original["filters"][0]["value"] = "构网"
    assert component_results.ComponentRequest.model_validate(original).scope_key() != before


def test_invalid_request_uses_component_error_envelope(client):
    node_case = next(case for case in PUBLICATIONS if case.request.node)
    request = node_case.request.model_dump(mode="json", exclude={"node"})
    response = client.post(API, json=request)
    assert response.status_code == 422
    assert response.json()["success"] is False
    assert response.json()["data"] is None
    assert "node.nodeId" in response.json()["message"]
    request["node"] = node_case.request.node.model_dump()
    request["filters"][0]["value"] = ["2025-02-30", "2025-12-31"]
    assert client.post(API, json=request).status_code == 422

    request = PUBLICATIONS[0].request.model_dump(mode="json", exclude={"cardId"})
    response = client.post(API, json=request)
    assert response.status_code == 422
    assert "cardId" in response.json()["message"]
    request["cardId"] = " "
    assert client.post(API, json=request).status_code == 422


def test_unconfigured_environment_returns_unavailable(client, monkeypatch):
    request = PUBLICATIONS[0].request.model_dump(mode="json")
    monkeypatch.delenv("COCKPIT_COMPONENT_DATASET", raising=False)
    assert client.post(API, json=request).json()["code"] == 503
    monkeypatch.setenv("COCKPIT_COMPONENT_DATASET", "prototype")
    monkeypatch.setenv("CONVERSATION_STORE", "off")
    assert client.post(API, json=request).json()["message"] == "卡片结果库未配置"


def test_storage_error_hides_connection_details(client, monkeypatch):
    from psycopg import OperationalError

    def unavailable(*args):
        raise OperationalError("private connection information")

    monkeypatch.setenv("COCKPIT_COMPONENT_DATASET", "prototype")
    monkeypatch.setattr(conversation_pg, "config", lambda: object())
    monkeypatch.setattr(component_results, "read_component", unavailable)
    response = client.post(API, json=PUBLICATIONS[0].request.model_dump(mode="json"))
    assert response.status_code == 503
    assert response.json()["message"] == "卡片结果库暂不可用"


@pytest.fixture
def postgres(monkeypatch):
    from psycopg.conninfo import conninfo_to_dict

    dsn = os.getenv("COCKPIT_TEST_PG_DSN")
    if not dsn:
        pytest.skip("set COCKPIT_TEST_PG_DSN to run against disposable PostgreSQL")
    target = conninfo_to_dict(dsn)
    schema = "cockpit_test_" + uuid4().hex
    monkeypatch.setenv("CONVERSATION_STORE", "postgres")
    for setting, value in {
        "HOST": target["host"], "PORT": target["port"], "DATABASE": target["dbname"],
        "USER": target["user"], "PASSWORD": target.get("password", ""), "SCHEMA": schema,
    }.items():
        monkeypatch.setenv("CONVERSATION_PG_" + setting, value)
    monkeypatch.setattr(conversation_pg, "_failure_until", 0)
    monkeypatch.setattr(conversation_pg, "_last", {"ok": None, "error": "", "at": 0.0})
    config = conversation_pg.config()
    conversation_pg.ensure_table(config)
    assert conversation_pg.upsert("workbench", "fixture-session", {"title": "history"})
    return config


def test_postgres_round_trip_preserves_history_and_exact_scope(client, postgres, monkeypatch):
    monkeypatch.setenv("COCKPIT_COMPONENT_DATASET", "prototype")
    assert component_results.publish_components(postgres, PUBLICATIONS, dataset="prototype") == 20
    for case in PUBLICATIONS:
        response = client.post(API, json=case.request.model_dump(mode="json"))
        assert response.status_code == 200
        assert response.json() == {"success": True, "code": case.code, "message": "ok", "data": case.data}

    original = PUBLICATIONS[0].request.model_dump(mode="json")
    mutations = [
        lambda body: body.update(cardId="unknown-card"),
        lambda body: body["filters"][0].update(value=["2024-01-01", "2024-12-31"]),
        lambda body: body["viewpoint"].update(value="产品部视角"),
        lambda body: body["embedPath"][0].update(tabId="different-placement"),
    ]
    for mutate in mutations:
        request = json.loads(json.dumps(original))
        mutate(request)
        response = client.post(API, json=request)
        assert response.status_code == 404
        assert response.json()["data"] is None
    order = next(case for case in PUBLICATIONS if case.request.node and case.request.node.nodeName == "订单")
    order_request = order.request.model_dump(mode="json")
    order_request["node"]["nodeId"] = "unknown-node"
    assert client.post(API, json=order_request).status_code == 404
    assert conversation_pg.count() == 1


def test_postgres_distinguishes_card_ids_at_the_same_location(client, postgres, monkeypatch):
    monkeypatch.setenv("COCKPIT_COMPONENT_DATASET", "prototype")
    original = next(case for case in PUBLICATIONS if case.request.cardId == "growth-summary")
    request = original.request.model_dump(mode="json")
    other = component_results.ComponentPublication(
        request={**request, "cardId": "growth-summary-extra"},
        data={"title": "另一张增长卡", "content": "另一张卡的分析内容"},
    )
    assert component_results.publish_components(postgres, [original, other], dataset="prototype") == 2
    for case in (original, other):
        response = client.post(API, json=case.request.model_dump(mode="json"))
        assert response.status_code == 200
        assert response.json()["data"] == case.data


def test_postgres_blocks_stale_writes_and_separates_prototype_results(client, postgres, monkeypatch):
    case = PUBLICATIONS[0]
    now = datetime.now(timezone.utc)
    assert component_results.publish_components(postgres, [case], dataset="prototype", published_at=now) == 1
    assert component_results.publish_components(postgres, [case], dataset="prototype", published_at=now) == 0
    monkeypatch.setenv("COCKPIT_COMPONENT_DATASET", "published")
    request = case.request.model_dump(mode="json")
    assert client.post(API, json=request).status_code == 404
    replacement = component_results.ComponentPublication(request=case.request, data={"items": []})
    assert component_results.publish_components(postgres, [replacement], published_at=now) == 1
    assert component_results.publish_components(postgres, [case], published_at=now - timedelta(days=1)) == 0
    assert client.post(API, json=request).json()["data"] == {"items": []}
    monkeypatch.setenv("COCKPIT_COMPONENT_DATASET", "prototype")
    assert client.post(API, json=request).json()["data"] == case.data
