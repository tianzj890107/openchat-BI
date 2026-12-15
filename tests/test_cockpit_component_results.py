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
from bi_agent.cockpit.component_contract import (
    ANALYSIS_CARD_ID,
    CHILD_FIELDS,
    CUSTOMER_FIELDS,
    MARKET_FORECAST_CARD,
    MARKET_SHARE_CARD,
    PLAN_DEVIATION_CARD,
    SHIPMENT_CONFIRMATION_CARD,
    SHIPMENT_POWER_FIELD,
)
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
    assert len(cases) == len({case.request.scope_key() for case in cases}) == 52
    assert len({case.request.cardId for case in cases}) == 24
    assert len({(case.request.cardId, case.request.node.nodeId if case.request.node else None)
                for case in cases}) == 26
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
        assert tuple(field["identifierCode"] for field in table["slots"]["tableFields"]) == CUSTOMER_FIELDS
        assert tuple(field["identifierCode"] for field in table["children"]["slots"]["tableFields"]) == CHILD_FIELDS
        assert rows[0]["覆盖率"]["value"] == pytest.approx(
            100 * rows[0]["商机预测合计(MWh)"]["value"] / rows[0]["规划目标(MWh)"]["value"],
        )
        assert rows[0]["商机列表"][0]["本年预测电量（MWh）"]["unit"] == "MWh"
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
        if case.request.cardId == PLAN_DEVIATION_CARD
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
    average_price = next(case for case in PUBLICATIONS if case.request.cardId == "average-price-trend")
    original = average_price.request.model_dump(mode="json")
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


def test_new_mix_and_shipment_samples_keep_both_views_and_full_rows():
    cases = {(case.request.cardId, case.request.viewpoint.value): case.data for case in PUBLICATIONS}
    for card_id, view, fields in (
        ("product-mix-summary", "总裁视角", ("电芯", "PACK", "其他")),
        ("customer-mix-summary", "产品部视角", ("战略客户", "重点客户", "一般客户")),
        ("regional-sales-mix-summary", "总裁视角", ("国内", "海外")),
        ("regional-sales-mix-summary", "产品部视角", ("运营商销售部", "集成商销售部")),
    ):
        chart = cases[card_id, view]["datasets"]["stacked-bar"]
        assert tuple(axis["identifierCode"] for axis in chart["slots"]["valueAxis"]) == fields
        assert [row["月份"] for row in chart["rows"]] == [f"截至{month}月" for month in range(1, 11)]
        assert all(row[field]["unit"] == "%" for row in chart["rows"] for field in fields)
    for view, rate in (("总裁视角", "4.39%"), ("产品部视角", "1.08%")):
        item = cases[SHIPMENT_CONFIRMATION_CARD, view]
        assert rate in item["content"]
        rows = item["datasets"]["table"]["rows"]
        assert len(rows) == len({row["订单编号"] for row in rows}) == 10
        assert [row["滞留天数"]["value"] for row in rows] == list(range(46, 36, -1))
        assert all(row["计划出货时间"].startswith("2026-") and row[SHIPMENT_POWER_FIELD]["unit"] == "GWh" for row in rows)


def test_market_mock_covers_distinct_date_scopes_in_both_views():
    for view in ("总裁视角", "产品部视角"):
        cases = {case.request.cardId: case for case in PUBLICATIONS if case.request.viewpoint.value == view}
        forecast = cases[MARKET_FORECAST_CARD]
        share = cases[MARKET_SHARE_CARD]
        assert forecast.request.filters[0].value == ["2026-01-01", "2030-12-31"]
        assert share.request.filters[0].value == ["2026-01-01", "2026-12-31"]
        assert {key: len(dataset["rows"]) for key, dataset in forecast.data["datasets"].items()} == {
            "grouped-bar": 15, "pivotTable": 50,
        }
        assert {key: len(dataset["rows"]) for key, dataset in share.data["datasets"].items()} == {
            "grouped-line": 30, "pivotTable": 40,
        }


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


@pytest.mark.parametrize("node", [None, {}, {"nodeId": "unknown"}, {"nodeId": 2109840325158682625}])
def test_shared_analysis_card_requires_a_known_string_node_id(client, node):
    case = next(case for case in PUBLICATIONS if case.request.cardId == ANALYSIS_CARD_ID)
    request = case.request.model_dump(mode="json", exclude={"node"})
    if node is not None:
        request["node"] = node
    response = client.post(API, json=request)
    assert response.status_code == 422
    assert response.json()["code"] == 10001
    assert "node" in response.json()["message"]


def test_unconfigured_database_returns_unavailable(client, monkeypatch):
    request = PUBLICATIONS[0].request.model_dump(mode="json")
    monkeypatch.setattr(conversation_pg, "config", lambda: None)
    monkeypatch.setattr(conversation_pg, "builtin_config", lambda: None)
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


def test_transient_connection_error_is_retried_with_read_timeout(client, monkeypatch):
    from psycopg import OperationalError

    calls = []

    def flaky(config, request, dataset):
        calls.append((config.connect_timeout, dataset))
        if len(calls) == 1:
            raise OperationalError("connection timeout")
        return {"title": "AI 分析", "content": "重试后返回"}

    monkeypatch.setattr(conversation_pg, "config", lambda: conversation_pg.builtin_config())
    monkeypatch.setattr(component_results, "read_component", flaky)
    request = PUBLICATIONS[0].request.model_dump(mode="json")
    response = client.post(API, json=request)
    assert response.status_code == 200
    assert response.json()["data"]["content"] == "重试后返回"
    assert calls == [(10, component_results.READ_DATASET), (10, component_results.READ_DATASET)]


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
    monkeypatch.setattr(component_results, "READ_DATASET", "prototype")
    conversation_pg.ensure_table(config)
    assert conversation_pg.upsert("workbench", "fixture-session", {"title": "history"})
    return config


def test_default_read_dataset_is_published():
    assert component_results.READ_DATASET == "published"


def test_postgres_round_trip_preserves_history_and_exact_scope(client, postgres):
    assert component_results.publish_components(postgres, PUBLICATIONS, dataset="prototype") == 52
    for case in PUBLICATIONS:
        request = case.request.model_dump(mode="json", exclude_none=True)
        expected_keys = {"cardId", "filters", "viewpoint"}
        if case.request.cardId == ANALYSIS_CARD_ID:
            expected_keys.add("node")
        assert request.keys() == expected_keys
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


def test_postgres_matches_each_analysis_node_to_its_legacy_scope(client, postgres):
    from psycopg import sql
    from psycopg.types.json import Jsonb

    cases = {case.request.node.nodeId: case for case in PUBLICATIONS
             if case.request.cardId == ANALYSIS_CARD_ID and case.request.viewpoint.value == "总裁视角"}
    ids = [
        ("2109840325158682625", "opportunity-analysis"),
        ("2109840573998350338", "order-analysis"),
        ("2109840696539136002", "delivery-analysis"),
    ]
    now = datetime.now(timezone.utc)
    component_results.publish_components(postgres, [PUBLICATIONS[0]], dataset="prototype", published_at=now)
    table = sql.Identifier(postgres.schema, component_results.TABLE)
    with conversation_pg._connect(postgres) as conn, conn.cursor() as cursor:
        for index, (node_id, alias) in enumerate(ids):
            case = cases[node_id]
            request = case.request.model_dump(mode="json", exclude_none=True)
            if index == 1:
                request["filters"] = _date_filter()
            legacy = {**request, "cardId": alias}
            legacy.pop("node")
            scope = component_results.ComponentRequest.model_validate(legacy).scope_key()
            assert component_results.ComponentRequest.model_validate(request).scope_key() == scope
            cursor.execute(sql.SQL("""
                INSERT INTO {} (dataset, scope_key, request, data, code, published_at)
                VALUES ('prototype', %s, %s, %s, 0, %s)
            """).format(table), (scope, Jsonb(legacy), Jsonb(case.data), now))

    for node_id, alias in ids:
        case = cases[node_id]
        request = case.request.model_dump(mode="json", exclude_none=True)
        response = client.post(API, json={**request, "filters": [], "node": {"nodeId": node_id}})
        assert response.json()["data"] == case.data
        response = client.post(API, json={**request, "cardId": alias, "filters": []})
        assert response.json()["data"] == case.data

    node_id, alias = ids[0]
    case = cases[node_id]
    legacy = component_results.ComponentPublication(
        request={**case.request.model_dump(mode="json"), "cardId": alias},
        componentType=case.componentType, data=case.data,
    )
    with pytest.raises(ValueError, match="重复组件范围"):
        component_results.publish_components(postgres, [case, legacy], dataset="prototype")
    assert component_results.publish_components(
        postgres, [legacy], dataset="prototype", published_at=now + timedelta(seconds=1),
    ) == 1
    with conversation_pg._connect(postgres) as conn, conn.cursor() as cursor:
        cursor.execute(sql.SQL("SELECT request FROM {} WHERE scope_key = %s").format(table),
                       (case.request.scope_key(),))
        request = cursor.fetchone()[0]
        assert request["cardId"] == ANALYSIS_CARD_ID
        assert request["node"]["nodeId"] == node_id


def test_postgres_applies_new_fields_when_reading_previous_payloads(client, postgres):
    from psycopg import sql
    from psycopg.types.json import Jsonb

    cases = {case.request.cardId: case for case in PUBLICATIONS
             if case.request.viewpoint.value == "总裁视角"}
    old_growth = {"items": [{"id": "opportunity", "risk": "原增长风险"}]}
    old_conversion = {"items": [{"id": "contract-sign", "risk": "原转化风险"}]}
    old_customer = {"title": "AI 总结", "content": "目标 1.2 GWh", "datasets": {"table": {"rows": [{
        "客户": "S1", "规划目标": "1.2GWh", "商机预测合计": "0.9GWh", "目标差距": "-0.3GWh",
        "覆盖率 (已签／未签／总)": "19%／38%／57%",
        "商机列表": [{"商机 ID": "old-opportunity", "电量": "0.25GWh", "预测金额": "0.01亿元"}],
    }]}}}
    now = datetime.now(timezone.utc)
    component_results.publish_components(postgres, [PUBLICATIONS[0]], dataset="prototype", published_at=now)
    table = sql.Identifier(postgres.schema, component_results.TABLE)
    with conversation_pg._connect(postgres) as conn, conn.cursor() as cursor:
        for card_id, data in (("growth-insight", old_growth), ("conversion-insight", old_conversion),
                              ("strategic-customers-summary", old_customer)):
            request = cases[card_id].request
            cursor.execute(sql.SQL("""
                INSERT INTO {} (dataset, scope_key, request, data, code, published_at)
                VALUES ('prototype', %s, %s, %s, 0, %s)
            """).format(table), (request.scope_key(), Jsonb(request.model_dump(mode="json")), Jsonb(data), now))

    for card_id, original, template in (
        ("growth-insight", old_growth, "2130853939575308289"),
        ("conversion-insight", old_conversion, "2130912652461916161"),
    ):
        response = client.post(API, json=cases[card_id].request.model_dump(mode="json"))
        assert response.json()["data"]["items"] == [{**original["items"][0], "templateId": template}]

    response = client.post(API, json=cases["strategic-customers-summary"].request.model_dump(mode="json"))
    data = response.json()["data"]
    assert data["content"] == "目标 1,200 MWh"
    row = data["datasets"]["table"]["rows"][0]
    assert row["目标差距(MWh)"]["value"] == 300
    assert row["覆盖率"] == {"value": 75, "unit": "%", "formatValue": "75.0"}
    assert row["商机列表"][0]["商机 ID"] == "old-opportunity"
    assert row["商机列表"][0]["本年预测金额（万元）"] == {"value": 100, "unit": "万元", "formatValue": "100"}


def test_postgres_new_card_ids_read_compatible_old_results_only(client, postgres):
    cases = {case.request.cardId: case for case in PUBLICATIONS
             if case.request.viewpoint.value == "总裁视角"}
    plan = cases[PLAN_DEVIATION_CARD]
    shipment = cases[SHIPMENT_CONFIRMATION_CARD]
    base = plan.request.model_dump(mode="json")
    outdated_data = {
        "title": "原电量图", "content": "电量占比",
        "datasets": {"line": {"slots": {"valueAxis": [{"identifierCode": "订单取消电量占比"}]}, "rows": []}},
    }
    older_plan = component_results.ComponentPublication(
        request={**base, "cardId": "order-cancellation-change-trend"},
        componentType=plan.componentType, data=outdated_data,
    )
    now = datetime.now(timezone.utc)
    component_results.publish_components(postgres, [older_plan], dataset="prototype", published_at=now)
    assert client.post(API, json=base).json()["code"] == 10003
    compatible_plan = older_plan.model_copy(update={"data": plan.data})
    shipment_data = {
        "title": "旧出货确认", "content": "已发布",
        "datasets": {"table": {"slots": {"tableFields": [
            {"identifierCode": "计划出货电量（MWh）", "label": "计划出货电量（MWh）"},
        ]}, "rows": [{"计划出货电量（MWh）": {"value": 200, "unit": "MWh"}, "滞留天数": 8}]}},
    }
    older_shipment = component_results.ComponentPublication(
        request={**shipment.request.model_dump(mode="json"), "cardId": "revenue-confirmation-summary"},
        componentType=shipment.componentType, data=shipment_data,
    )
    component_results.publish_components(
        postgres, [compatible_plan, older_shipment], dataset="prototype", published_at=now + timedelta(seconds=1),
    )
    assert client.post(API, json=base).json()["data"] == plan.data
    request = shipment.request.model_dump(mode="json")
    response = client.post(API, json=request)
    table = response.json()["data"]["datasets"]["table"]
    assert table["slots"]["tableFields"][0]["identifierCode"] == SHIPMENT_POWER_FIELD
    assert table["rows"] == [{
        SHIPMENT_POWER_FIELD: {"value": 0.2, "unit": "GWh", "formatValue": "0.2"},
        "滞留天数": {"value": 8, "formatValue": "8"},
    }]
    assert client.post(API, json={**request, "filters": []}).json()["data"] == response.json()["data"]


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


def test_market_forecast_matches_non_date_filters_across_year_scopes():
    def request_for(values, viewpoint="总裁视角"):
        return component_results.ComponentRequest.model_validate({
            "cardId": MARKET_FORECAST_CARD,
            "filters": [{
                "identifierCode": "time", "operator": {"code": "BETWEEN", "type": "DATE"},
                "value": values, "valueType": "ABSOLUTE",
            }],
            "viewpoint": {"value": viewpoint},
        })

    stored_request = request_for(["2026-01-01", "2030-12-31"]).model_dump(mode="json")
    data = {"title": "AI 分析 · 区域增长风险", "content": "2026-2030 预测"}
    assert component_results._select_market_forecast_row(
        request_for(["2025-01-01", "2025-12-31"]),
        [(stored_request, data)],
    ) == data
    assert component_results._select_market_forecast_row(
        request_for(["2025-01-01", "2025-12-31"], "产品部视角"),
        [(stored_request, data)],
    ) is None
    other = component_results.ComponentRequest.model_validate({
        "cardId": MARKET_FORECAST_CARD,
        "filters": [{
            "identifierCode": "time", "operator": {"code": "BETWEEN", "type": "DATE"},
            "value": ["2025-01-01", "2025-12-31"], "valueType": "ABSOLUTE",
        }, {
            "identifierCode": "territory",
            "operator": {"code": "EQ", "type": "STRING"},
            "value": "全球", "valueType": "ABSOLUTE",
        }],
        "viewpoint": {"value": "总裁视角"},
    })
    assert component_results._select_market_forecast_row(other, [(stored_request, data)]) is None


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
