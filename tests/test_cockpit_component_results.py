"""Contract and optional integration tests for the frontend component reader."""
import json
import os
from datetime import datetime, timedelta, timezone
from decimal import Decimal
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
    assert len(cases) == len({case.request.scope_key() for case in cases}) == 50
    assert len({case.request.cardId for case in cases}) == 25
    assert {case.componentType for case in cases} == {
        "ai-risk-cards", "ai-summary-card", "ai-risk-insight-cards", "ai-risk-analysis-cards", "table",
    }
    assert {case.request.viewpoint.value for case in cases} == {"总裁视角", "产品部视角"}
    strategic = [case for case in cases if case.request.cardId == "strategic-customers-summary"]
    assert len(strategic) == 2
    for case in strategic:
        table = case.data["datasets"]["table"]
        rows = table["rows"]
        assert [row["客户"] for row in rows] == [f"S{number}" for number in range(1, 21)]
        assert len(rows[0]["商机列表"]) == 6
        assert table["children"]["slots"]["tableFields"][0]["identifierCode"] == "商机 ID"
    no_opportunity = next(case for case in cases if case.request.cardId == "no-opportunity-summary")
    assert len(no_opportunity.data["datasets"]["table"]["rows"]) == 10
    details = [case for case in cases if case.componentType == "table"]
    assert len(details) == 4
    assert all(case.data["slots"]["tableFields"] and len(case.data["rows"]) == 6 for case in details)
    growth_summary = {
        case.request.viewpoint.value: case.data for case in cases
        if case.request.cardId == "growth-summary"
    }
    assert "覆盖年度目标87.8%" in growth_summary["总裁视角"]["content"]
    assert "覆盖年度目标75.6%" in growth_summary["产品部视角"]["content"]


def test_plan_deviation_line_uses_prototype_amounts_and_injected_slots():
    cases = {
        case.request.viewpoint.value: case.data for case in PUBLICATIONS
        if case.request.cardId == "order-cancellation-change-trend"
    }
    assert set(cases) == {"总裁视角", "产品部视角"}
    for viewpoint, totals in {"总裁视角": ("51.9", "101.7"), "产品部视角": ("12.7", "25.0")}.items():
        data = cases[viewpoint]
        line = data["datasets"]["line"]
        assert [axis["identifierCode"] for axis in line["slots"]["categoryAxis"]] == ["月份"]
        assert [axis["identifierCode"] for axis in line["slots"]["valueAxis"]] == ["计划内减量", "计划外增量"]
        assert [row["月份"] for row in line["rows"]] == [f"{month}月" for month in range(1, 11)]
        for series, total in zip(("计划内减量", "计划外增量"), totals):
            cells = [row[series] for row in line["rows"]]
            assert all(cell["unit"] == "亿元" and cell["value"] > 0 for cell in cells)
            assert sum(Decimal(str(cell["value"])) for cell in cells).quantize(Decimal("0.1")) == Decimal(total)
            assert f"本年度累计{series}：{total}亿元" in data["content"]


def test_scope_uses_filter_values_and_excludes_display_metadata():
    order = next(case for case in PUBLICATIONS if case.request.cardId == "order-analysis")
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
    original["componentId"] = "new-component"
    original["embedPath"] = [{"containerId": "another-page"}]
    original["node"] = {"nodeId": "another-node"}
    original["componentType"] = "old-component-type"
    original["filters"].reverse()
    assert component_results.ComponentRequest.model_validate(original).scope_key() == before
    original["filters"][0]["value"] = "构网"
    assert component_results.ComponentRequest.model_validate(original).scope_key() != before


def test_invalid_request_uses_component_error_envelope(client):
    request = PUBLICATIONS[0].request.model_dump(mode="json", exclude={"cardId"})
    response = client.post(API, json=request)
    assert response.status_code == 422
    assert response.json()["success"] is False
    assert response.json()["data"] is None
    assert "cardId" in response.json()["message"]
    request["cardId"] = " "
    assert client.post(API, json=request).status_code == 422
    request["cardId"] = PUBLICATIONS[0].request.cardId
    request["filters"][0]["value"] = ["2025-02-30", "2025-12-31"]
    assert client.post(API, json=request).status_code == 422


def test_unconfigured_database_returns_unavailable(client, monkeypatch):
    request = PUBLICATIONS[0].request.model_dump(mode="json")
    monkeypatch.setattr(conversation_pg, "config", lambda: None)
    response = client.post(API, json=request)
    assert response.status_code == 503
    assert response.json()["message"] == "卡片结果库未配置"


def test_storage_error_hides_connection_details(client, monkeypatch):
    from psycopg import OperationalError

    def unavailable(*args):
        raise OperationalError("private connection information")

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


def test_postgres_round_trip_preserves_history_and_exact_scope(client, postgres):
    assert component_results.publish_components(postgres, PUBLICATIONS, dataset="prototype") == 50
    for case in PUBLICATIONS:
        request = case.request.model_dump(mode="json")
        assert request.keys() == {"cardId", "filters", "viewpoint"}
        response = client.post(API, json=request)
        assert response.status_code == 200
        assert response.json() == {"success": True, "code": 200, "message": "ok", "data": case.data}

    original = PUBLICATIONS[0].request.model_dump(mode="json")
    mutations = [
        lambda body: body.update(cardId="unknown-card"),
        lambda body: body["filters"][0].update(value=["2024-01-01", "2024-12-31"]),
        lambda body: body["viewpoint"].update(value="其他视角"),
    ]
    for mutate in mutations:
        request = json.loads(json.dumps(original))
        mutate(request)
        response = client.post(API, json=request)
        assert response.status_code == 200
        assert response.json()["code"] == 10003
        assert response.json()["data"] is None
    assert conversation_pg.count() == 1


def test_postgres_distinguishes_card_ids_in_the_same_business_scope(client, postgres):
    original = next(case for case in PUBLICATIONS if case.request.cardId == "growth-summary")
    request = original.request.model_dump(mode="json")
    other = component_results.ComponentPublication(
        request={**request, "cardId": "growth-summary-extra"},
        componentType=original.componentType,
        data={"title": "另一张增长卡", "content": "另一张卡的分析内容"},
    )
    assert component_results.publish_components(postgres, [original, other], dataset="prototype") == 2
    for case in (original, other):
        response = client.post(API, json=case.request.model_dump(mode="json"))
        assert response.status_code == 200
        assert response.json()["data"] == case.data


def test_postgres_reads_existing_results_with_the_new_request(client, postgres):
    from psycopg import sql
    from psycopg.types.json import Jsonb

    case = next(case for case in PUBLICATIONS if case.request.cardId == "strategic-customers-summary")
    now = datetime.now(timezone.utc)
    component_results.publish_components(postgres, [PUBLICATIONS[0]], dataset="prototype", published_at=now)
    request = case.request.model_dump(mode="json")
    older_request = {**request, "componentId": "old-component", "embedPath": []}
    with conversation_pg._connect(postgres) as conn, conn.cursor() as cursor:
        cursor.execute(sql.SQL("""
            INSERT INTO {} (dataset, scope_key, request, data, code, published_at)
            VALUES ('prototype', 'old-key', %s, %s, 0, %s)
        """).format(sql.Identifier(postgres.schema, component_results.TABLE)),
            (Jsonb(older_request), Jsonb(case.data), now))
    response = client.post(API, json=request)
    assert response.status_code == 200
    assert response.json() == {"success": True, "code": 200, "message": "ok", "data": case.data}
    request["filters"][0]["value"] = ["2025-01-01", "2025-12-31"]
    no_result = client.post(API, json=request)
    assert no_result.status_code == 200 and no_result.json()["code"] == 10003


def test_postgres_blocks_stale_writes_and_separates_prototype_results(client, postgres, monkeypatch):
    case = PUBLICATIONS[0]
    now = datetime.now(timezone.utc)
    assert component_results.publish_components(postgres, [case], dataset="prototype", published_at=now) == 1
    assert component_results.publish_components(postgres, [case], dataset="prototype", published_at=now) == 0
    monkeypatch.setattr(component_results, "READ_DATASET", "published")
    request = case.request.model_dump(mode="json")
    no_result = client.post(API, json=request)
    assert no_result.status_code == 200 and no_result.json()["code"] == 10003
    replacement = component_results.ComponentPublication(
        request=case.request, componentType=case.componentType, data={"items": []},
    )
    assert component_results.publish_components(postgres, [replacement], published_at=now) == 1
    assert component_results.publish_components(postgres, [case], published_at=now - timedelta(days=1)) == 0
    assert client.post(API, json=request).json()["data"] == {"items": []}
    monkeypatch.setattr(component_results, "READ_DATASET", "prototype")
    assert client.post(API, json=request).json()["data"] == case.data


def _request(card_id="overview-risks", filters=None, value="产品部视角", label=None):
    return component_results.ComponentRequest(
        cardId=card_id,
        filters=filters or [],
        viewpoint=component_results.Viewpoint(value=value, label=label),
    )


def _date_filter(begin="2025-01-01", end="2025-12-31"):
    return [{"identifierCode": "YWLN_D044", "operator": {"code": "BETWEEN", "type": "DATE"},
             "value": [begin, end], "valueType": "ABSOLUTE"}]


def test_org_id_in_viewpoint_value_falls_back_to_the_view_label():
    request = _request(value="1451387238169129011", label="产品部视角")
    assert component_results._viewpoint_name("1451387238169129011", "产品部视角") == "产品部视角"
    assert component_results._normalise_request(request).viewpoint.value == "产品部视角"
    # A real view name (or a numeric value without a label) is left untouched.
    assert component_results._viewpoint_name("产品部视角", "产品部视角") == "产品部视角"
    assert component_results._viewpoint_name("1451387238169129011", "") == "1451387238169129011"


def test_empty_filters_reuse_the_only_published_filter_set():
    request = _request()
    stored = [{"cardId": "overview-risks", "filters": _date_filter(), "viewpoint": {"value": "产品部视角"}},
              {"cardId": "overview-risks", "filters": _date_filter(), "viewpoint": {"value": "产品部视角"}}]
    retry = component_results._request_with_published_filters(request, stored)
    assert retry is not None and len(retry.filters) == 1
    assert retry.filters[0].identifierCode == "YWLN_D044"
    expected = component_results.ComponentRequest(
        cardId="overview-risks",
        filters=component_results._request_with_published_filters(
            request, [{"filters": _date_filter()}]).filters,
        viewpoint=component_results.Viewpoint(value="产品部视角"),
    )
    assert retry.scope_key() == expected.scope_key()


def test_empty_filters_stay_unmatched_when_publishes_are_ambiguous_or_absent():
    request = _request()
    two_variants = [{"filters": _date_filter()},
                    {"filters": _date_filter("2026-01-01", "2026-12-31")}]
    assert component_results._request_with_published_filters(request, two_variants) is None
    assert component_results._request_with_published_filters(request, []) is None
    assert component_results._request_with_published_filters(request, [{"filters": []}]) is None


def test_page_alias_and_time_identifier_match_the_published_scope():
    page = component_results.ComponentRequest(
        cardId="overview-risks",
        filters=[{"alias": "年度", "identifierCode": "time",
                  "operator": {"code": "BETWEEN", "type": "DATE"},
                  "value": ["2025-01-01", "2025-12-31"], "valueType": "ABSOLUTE"}],
        viewpoint=component_results.Viewpoint(value="产品部视角", label="产品部视角"),
    )
    stored = component_results.ComponentRequest(
        cardId="overview-risks",
        filters=[{"identifierCode": "YWLN_D044",
                  "operator": {"code": "BETWEEN", "type": "DATE"},
                  "value": ["2025-01-01", "2025-12-31"], "valueType": "ABSOLUTE"}],
        viewpoint=component_results.Viewpoint(value="产品部视角"),
    )
    assert page.scope_key() == stored.scope_key()
