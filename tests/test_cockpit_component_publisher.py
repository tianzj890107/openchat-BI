from copy import deepcopy
from decimal import Decimal

import pytest
from pydantic import ValidationError

from bi_agent.cockpit import component_publisher
from bi_agent.cockpit.component_contract import (
    ANALYSIS_CARD_ID, MARKET_FORECAST_CARD, MARKET_SHARE_CARD, PLAN_DEVIATION_CARD,
    SHIPMENT_CONFIRMATION_CARD, SHIPMENT_POWER_FIELD,
)
from bi_agent.cockpit.component_results import ComponentPublication
from bi_agent.cockpit.component_publisher import ComponentEvidence, Interpretation, build_publications
from bi_agent.cockpit.component_workbooks import CARD_REQUIREMENTS, WorkbookDefinitions
from scripts.publish_cockpit_components import interpret_with_agent
from scripts.seed_cockpit_component_results import load_publications


@pytest.fixture
def definitions():
    expressions = {
        "R017": "商机预测覆盖率=商机预测电量÷年度出货量目标×100%",
        "R054": "L1 覆盖率≥120%／L2 100%≤覆盖率＜120%／L3 87.8%≤覆盖率＜100%／L4 覆盖率＜87.8%",
        "R043": "滞留天数=观察日−计划出货日",
        "R073": "Δ=出货实绩金额−销售目标金额；计划内减量=max(−Δ,0)；计划外增量=max(Δ,0)",
        "R081": "p=未按计划出货金额÷同期累计销售额实绩×100%；0≤p<5→L1；5≤p<10→L2；10≤p≤20→L3；p>20→L4",
    }
    return WorkbookDefinitions(
        terms={},
        rules={code: {"规则表达式": text} for code, text in expressions.items()},
        risks={f"F{index:03d}": {"风险名称": name} for index, name in enumerate(("市场", "客户", "商机", "推新"), 3)},
        causes={"C005": {"根因名称": "商机储备不足", "关联风险": "F001 增长风险；F005 商机"}},
        metrics=(),
        requirements=({"卡片编码": "HOME-01", "AI 分析方向": "核查覆盖和商机证据"},),
    )


@pytest.fixture
def sample():
    def order(number):
        return {
            "order_id": f"test-{number:02d}", "customer": "样例客户", "name": "隔离测试订单",
            "region": "国内", "department": "样例产品部", "application": "测试", "product_type": "PACK",
            "model": "样例型号", "planned_mwh": "12.5", "planned_date": "2026-01-10",
            "pending_yuan": "1000000", "salesperson": "样例代表",
        }

    return {
        "source_revision": "isolated-test",
        "viewpoint": "总裁视角",
        "as_of": "2026-02-28",
        "captured_at": "2026-03-01T01:00:00+08:00",
        "filters": [{
            "identifierCode": "YWLN_D044", "operator": {"code": "BETWEEN", "type": "DATE"},
            "value": ["2026-01-01", "2026-12-31"], "valueType": "ABSOLUTE",
        }],
        "growth": {
            "forecast_gwh": "87.8", "annual_target_gwh": "100",
            "observations": [{
                "id": "g1", "dimension": "opportunity", "label": "预测电量缺口",
                "value": "12.2", "unit": "GWh", "candidate_causes": ["C005"],
            }],
        },
        "delivery": {
            "sales_yuan": "240000000",
            "unshipped_orders": [order(number) for number in reversed(range(12))],
            "plan": [
                {"month": "2026-01", "model": "MB31", "customer": "A", "actual_yuan": "100", "target_yuan": "100000100"},
                {"month": "2026-01", "model": "MB31", "customer": "B", "actual_yuan": "200000100", "target_yuan": "100"},
                {"month": "2026-02", "model": "MB31", "customer": "A", "actual_yuan": "100000000", "target_yuan": "200000000"},
            ],
        },
    }


def test_maps_all_existing_card_ids():
    assert set(CARD_REQUIREMENTS) == {
        row.request.cardId for row in load_publications()
    }


@pytest.fixture
def market_sample(sample):
    sample.pop("growth")
    sample.pop("delivery")
    sample["filters"].append({
        "identifierCode": "territory", "operator": {"code": "EQ", "type": "STRING"},
        "valueType": "ABSOLUTE", "value": "全球",
    })
    sample["market_forecast"] = [
        {"year": year, "by_product_gwh": {"大储": 80 + increase, "小储": 15, "其他": 5},
         "by_region_gwh": {"中国": 50 + increase, "海外": 50}}
        for year, increase in ((2026, 0), (2027, 12), (2028, 20), (2029, 35), (2030, 50))
    ]
    sample["market_shipments"] = [
        {"month": "2026-01", "global_gwh": 100, "vendor_gwh": {"甲": 30, "乙": 20, "丙": 10, "丁": 7}},
        {"month": "2026-02", "global_gwh": 120, "vendor_gwh": {"甲": 33, "乙": 22, "丙": 14, "丁": 10}},
    ]
    return sample


def test_market_publications_use_forecast_and_annual_filters(market_sample, definitions):
    rows = build_publications(ComponentEvidence.model_validate(market_sample), definitions)
    by_card = {row.request.cardId: row for row in rows}
    forecast = by_card[MARKET_FORECAST_CARD]
    share = by_card[MARKET_SHARE_CARD]
    assert forecast.request.filters[0].value == ["2026-01-01", "2030-12-31"]
    assert share.request.filters[0].value == ["2026-01-01", "2026-12-31"]
    assert all(row.request.filters[1].value == "全球" for row in rows)
    grouped = forecast.data["datasets"]["grouped-bar"]
    assert len(grouped["rows"]) == 15
    assert grouped["slots"]["group"][0]["groupDisplay"] == "stack"
    assert forecast.data["datasets"]["pivotTable"]["rows"][-1]["规模"]["value"] == 150
    shares = share.data["datasets"]["grouped-line"]["rows"]
    assert shares[3] == {"月份": "2月", "厂商": "甲", "份额": {"value": 27.5, "unit": "%", "formatValue": "27.50"}}
    assert {row["厂商"] for row in share.data["datasets"]["pivotTable"]["rows"]} == {"甲", "乙", "丙", "全球"}

    wrong_unit = deepcopy(forecast.data)
    wrong_unit["datasets"]["grouped-bar"]["rows"][0]["规模"]["unit"] = "%"
    with pytest.raises(ValidationError):
        ComponentPublication(request=forecast.request, componentType=forecast.componentType, data=wrong_unit)


@pytest.mark.parametrize("issue", ["forecast_missing_year", "forecast_unbalanced", "shipment_missing_month", "shipment_over_total"])
def test_market_publication_requires_consistent_evidence(market_sample, issue):
    if issue == "forecast_missing_year":
        market_sample["market_forecast"].pop(1)
    elif issue == "forecast_unbalanced":
        market_sample["market_forecast"][0]["by_region_gwh"]["中国"] = 10
    elif issue == "shipment_missing_month":
        market_sample["market_shipments"].pop()
    else:
        market_sample["market_shipments"][0]["vendor_gwh"]["甲"] = 200
    with pytest.raises(ValidationError):
        ComponentEvidence.model_validate(market_sample)


def test_generates_same_scope_facts_and_datasets(sample, definitions):
    def select(context):
        assert context["analysis_directions"] == ["核查覆盖和商机证据"]
        assert context["observations"]["g1"]["value"] == "12.2"
        return Interpretation(observation_ids=["g1"], causes={"g1": ["C005"]})

    rows = build_publications(ComponentEvidence.model_validate(sample), definitions, interpret=select)
    assert all(row.request.viewpoint.value == "总裁视角" for row in rows)
    assert all(row.request.filters[0].value == ["2026-01-01", "2026-12-31"] for row in rows)
    cards = {row.request.cardId: row.data for row in rows}
    assert set(cards) == {
        "growth-summary", "growth-insight", PLAN_DEVIATION_CARD, SHIPMENT_CONFIRMATION_CARD,
        "overview-risks", "sales-shipment-summary",
        ANALYSIS_CARD_ID,
    }
    assert "87.8%" in cards["growth-summary"]["content"]
    assert cards["growth-insight"]["items"][2]["level"] == 3
    assert cards["growth-insight"]["items"][2]["templateId"] == "2130853939575308289"
    assert cards["growth-insight"]["items"][2]["rootCause"] == "待核查：商机储备不足"
    assert "level" not in cards["growth-insight"]["items"][0]
    summary = cards[SHIPMENT_CONFIRMATION_CARD]
    assert "12 笔" in summary["content"]
    assert "5.00%，等级 L2" in summary["content"]
    detail = summary["datasets"]["table"]["rows"]
    assert [item["订单编号"] for item in detail] == [f"test-{i:02d}" for i in range(10)]
    assert detail[0][SHIPMENT_POWER_FIELD]["value"] == 0.0125
    assert detail[0][SHIPMENT_POWER_FIELD]["unit"] == "GWh"
    assert detail[0]["滞留天数"] == {"value": 49, "formatValue": "49"}
    line = cards[PLAN_DEVIATION_CARD]["datasets"]["line"]["rows"]
    assert [row["月份"] for row in line] == ["1月", "2月"]
    assert [(row["计划内减量"]["value"], row["计划外增量"]["value"]) for row in line] == [(1, 2), (1, 0)]
    assert "计划外增量：2.00 亿元" in cards[PLAN_DEVIATION_CARD]["content"]


@pytest.mark.parametrize("mutation", ["coverage_rules", "duplicate_order", "missing_month"])
def test_blocks_inconsistent_workbook_or_evidence_before_publishing(sample, definitions, mutation):
    if mutation == "coverage_rules":
        definitions.rules["R054"]["规则表达式"] = "L1 覆盖率≥105%"
        with pytest.raises(ValueError, match="R017/R054"):
            build_publications(ComponentEvidence.model_validate(sample), definitions)
        return
    if mutation == "duplicate_order":
        sample["delivery"]["unshipped_orders"].append(sample["delivery"]["unshipped_orders"][0])
    else:
        sample["delivery"]["plan"].pop()
    with pytest.raises(ValidationError):
        ComponentEvidence.model_validate(sample)


def test_rejects_agent_result_before_invoking_writer(sample, definitions, monkeypatch):
    def bad_write(*args, **kwargs):
        pytest.fail("invalid analysis must not change the database")

    monkeypatch.setattr(component_publisher, "publish_components", bad_write)
    with pytest.raises(ValueError, match="未知的证据"):
        component_publisher.publish_evidence(
            object(), ComponentEvidence.model_validate(sample), definitions,
            interpret=lambda _: Interpretation(observation_ids=["fabricated"]),
        )


def test_zero_denominators_have_no_grade(sample, definitions):
    sample["growth"]["annual_target_gwh"] = "0"
    sample["delivery"]["sales_yuan"] = Decimal(0)
    rows = build_publications(ComponentEvidence.model_validate(sample), definitions)
    cards = {row.request.cardId: row.data for row in rows}
    assert "待评估" in cards["growth-summary"]["content"]
    assert "level" not in cards["growth-insight"]["items"][2]
    assert "等级待评估" in cards[SHIPMENT_CONFIRMATION_CARD]["content"]


def test_routes_each_observation_only_to_associated_cause(sample, definitions):
    altered = deepcopy(sample)
    altered["growth"]["observations"][0]["dimension"] = "market"
    with pytest.raises(ValueError, match="未关联风险 F003"):
        build_publications(ComponentEvidence.model_validate(altered), definitions)


@pytest.mark.parametrize("stop_reason", ["end_turn", "max_tokens"])
def test_agent_adapter_requires_a_complete_structured_selection(stop_reason, monkeypatch):
    from bi_agent.llm import provider

    def stream(_, __, allowed_tools, **options):
        assert not allowed_tools
        assert options["model_key"] == "recorded"
        yield {"type": "text_delta", "text": '{"observation_ids":["g1"],"causes":{}}'}
        yield {"type": "message_end", "stop_reason": stop_reason}

    monkeypatch.setattr(provider, "stream_message", stream)
    if stop_reason == "end_turn":
        assert interpret_with_agent("recorded", {}).observation_ids == ["g1"]
    else:
        with pytest.raises(ValueError, match="未完成卡片交付"):
            interpret_with_agent("recorded", {})
