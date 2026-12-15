"""V1.6 both-viewpoint coverage and threshold boundary tests."""
from __future__ import annotations

from decimal import Decimal
from pathlib import Path

import pytest
from pydantic import ValidationError

from bi_agent.cockpit import component_rules as rules
from bi_agent.cockpit.component_contract import ANALYSIS_CARD_ID
from bi_agent.cockpit.component_publisher import ComponentEvidence, build_publications
from bi_agent.cockpit.component_workbooks import CARD_REQUIREMENTS, load_definitions

WORKBOOK_DIR = Path(__file__).resolve().parents[1] / "docs" / "亿纬锂能"
MONTHS = [f"2026-{month:02d}" for month in range(1, 11)]


def _build_evidence(viewpoint: str) -> dict:
    customers = [
        {"customer": "S1 战略客户", "tier": "战略大客户", "target_mwh": 1200,
         "signed_forecast_mwh": 400, "unsigned_forecast_mwh": 300, "ordered_mwh": 500,
         "salesperson": "李强", "forecast_complete": True,
         "opportunities": [
             {"opportunity_id": "O1", "name": "S1项目", "product_type": "PACK", "model": "MB31",
              "sales_center": "国内电力产品部", "stage": "技术交流", "signed": True,
              "forecast_mwh": 400, "forecast_wan_yuan": 8000, "salesperson": "李强"},
             {"opportunity_id": "O2", "name": "S1二期", "product_type": "PACK", "model": "MB56",
              "sales_center": "国内电力产品部", "stage": "技术交流", "signed": False,
              "forecast_mwh": 300, "forecast_wan_yuan": 6000, "salesperson": "李强"},
         ]},
        {"customer": "S2 战略客户", "tier": "战略大客户", "target_mwh": 1000,
         "signed_forecast_mwh": 0, "unsigned_forecast_mwh": 0, "ordered_mwh": 0,
         "salesperson": "张伟", "forecast_complete": True, "opportunities": []},
        {"customer": "S3 战略客户", "tier": "战略大客户", "target_mwh": 800,
         "signed_forecast_mwh": 200, "unsigned_forecast_mwh": 450, "ordered_mwh": 200,
         "salesperson": "王芳", "forecast_complete": True,
         "opportunities": [
             {"opportunity_id": "O3", "name": "S3项目", "product_type": "电芯", "model": "MB31",
              "sales_center": "国际电力产品部", "stage": "技术交流", "signed": False,
              "forecast_mwh": 450, "forecast_wan_yuan": 9000, "salesperson": "王芳"},
         ]},
        {"customer": "K1 核心客户", "tier": "核心大客户", "target_mwh": 900,
         "signed_forecast_mwh": 300, "unsigned_forecast_mwh": 200, "ordered_mwh": 300,
         "salesperson": "赵敏", "forecast_complete": True,
         "opportunities": [
             {"opportunity_id": "O4", "name": "K1项目", "product_type": "PACK", "model": "MB56",
              "sales_center": "国内电力产品部", "stage": "商机获取", "signed": False,
              "forecast_mwh": 200, "forecast_wan_yuan": 4000, "salesperson": "赵敏"},
         ]},
        {"customer": "K2 重点客户", "tier": "重要大客户", "target_mwh": 700,
         "signed_forecast_mwh": 350, "unsigned_forecast_mwh": 0, "ordered_mwh": 300,
         "salesperson": "周杰", "forecast_complete": True, "opportunities": []},
        {"customer": "K3 重点客户", "tier": "产品线大客户", "target_mwh": 600,
         "signed_forecast_mwh": 0, "unsigned_forecast_mwh": 0, "ordered_mwh": 0,
         "salesperson": "吴磊", "forecast_complete": False, "opportunities": []},
        {"customer": "G1 一般客户", "tier": "一般客户", "target_mwh": 300,
         "signed_forecast_mwh": 100, "unsigned_forecast_mwh": 0, "ordered_mwh": 50,
         "salesperson": "郑爽", "forecast_complete": True, "opportunities": []},
    ]
    orders = []
    for index, month in enumerate(MONTHS):
        for model, base_amount, base_vol in (("MB31", 110, 100), ("LF100L", 90, 100), ("MB56", 80, 100)):
            amount = Decimal(base_amount - index * 2) * Decimal("1000000")
            orders.append({
                "month": month, "model": model, "customer": "S1 战略客户",
                "customer_tier": "战略大客户", "amount_yuan": str(amount),
                "volume_gwh": str(Decimal(base_vol) / 1000), "gross_margin_pct": "14",
            })
        orders.append({
            "month": month, "model": "MB56", "customer": "K1 核心客户",
            "customer_tier": "核心大客户", "amount_yuan": str(Decimal(40 + index) * 1000000),
            "volume_gwh": "0.1", "gross_margin_pct": "10",
        })
    shipments = []
    for index, month in enumerate(MONTHS):
        shipments.extend([
            {"month": month, "product_type": "电芯", "customer_tier": "战略大客户",
             "region": "国内", "department": "运营商销售部", "volume_gwh": str(60 + index)},
            {"month": month, "product_type": "PACK", "customer_tier": "重要大客户",
             "region": "海外", "department": "集成商销售部", "volume_gwh": str(40 - index * 0.8)},
            {"month": month, "product_type": "其他", "customer_tier": "一般客户",
             "region": "国内", "department": "集成商销售部", "volume_gwh": "10"},
        ])
    coordination = []
    for index, month in enumerate(MONTHS):
        coordination.extend([
            {"month": month, "customer": "S1 战略客户", "salesperson": "李强",
             "department": "运营商销售部", "sales_forecast_gwh": "5", "actual_orders_gwh": "4",
             "capacity_gwh": "4.5"},
            {"month": month, "customer": "S2 战略客户", "salesperson": "张伟",
             "department": "集成商销售部", "sales_forecast_gwh": "4", "actual_orders_gwh": "4.5",
             "capacity_gwh": "3.5"},
            {"month": month, "customer": "K1 核心客户", "salesperson": "赵敏",
             "department": "运营商销售部", "sales_forecast_gwh": "3", "actual_orders_gwh": "2.5",
             "capacity_gwh": "2.5"},
        ])
    plan = []
    for index, month in enumerate(MONTHS):
        plan.append({
            "month": month, "model": "MB31", "customer": "S3 战略客户",
            "actual_yuan": str(Decimal(100 - index * 2) * 1000000),
            "target_yuan": str(Decimal(120 - index * 2) * 1000000),
        })
        plan.append({
            "month": month, "model": "LF100L", "customer": "S2 战略客户",
            "actual_yuan": str(Decimal(130) * 1000000), "target_yuan": str(Decimal(110) * 1000000),
        })
    forecast = [
        {"year": 2026, "by_product_gwh": {"大储": 480, "小储": 200, "其他": 120},
         "by_region_gwh": {"中国": 400, "北美": 200, "欧洲": 200}},
        {"year": 2027, "by_product_gwh": {"大储": 540, "小储": 225, "其他": 135},
         "by_region_gwh": {"中国": 450, "北美": 225, "欧洲": 225}},
        {"year": 2028, "by_product_gwh": {"大储": 600, "小储": 250, "其他": 150},
         "by_region_gwh": {"中国": 500, "北美": 250, "欧洲": 250}},
        {"year": 2029, "by_product_gwh": {"大储": 672, "小储": 280, "其他": 168},
         "by_region_gwh": {"中国": 560, "北美": 280, "欧洲": 280}},
        {"year": 2030, "by_product_gwh": {"大储": 744, "小储": 310, "其他": 186},
         "by_region_gwh": {"中国": 641, "北美": 300, "欧洲": 299}},
    ]
    market_months = []
    for index, month in enumerate(MONTHS):
        market_months.append({
            "month": month, "global_gwh": "100",
            "vendor_gwh": {
                "宁德时代": "30", "厦门海辰": "15",
                "中创新航": "13" if index == len(MONTHS) - 1 else "11",
                "EVE": "12", "楚能新能源": "5",
            },
        })
    lost = [
        {"opportunity_id": "L1", "stage": "acquire", "gwh": "1.0", "customer": "S2 战略客户",
         "reason": "其他", "note": "预算冻结"},
        {"opportunity_id": "L2", "stage": "quote", "gwh": "0.8", "customer": "K1 核心客户",
         "reason": "价格原因", "note": ""},
        {"opportunity_id": "L3", "stage": "bid", "gwh": "0.5", "customer": "S1 战略客户",
         "reason": "价格原因", "note": "报价高"},
        {"opportunity_id": "L4", "stage": "delivery", "gwh": "0.4", "customer": "S3 战略客户",
         "reason": "交付原因", "note": ""},
    ]
    unsigned = [
        {"opportunity_id": f"U{index}",
         "customer": "S3 战略客户" if index < 2 else "S1 战略客户",
         "project_name": f"未签项目{index}", "gwh": str(round(0.5 - 0.03 * index, 2)),
         "days": 40 + index * 2, "stage": "tech"}
        for index in range(12)
    ]
    stages = [
        {"stage": "acquire", "unfinished_count": 24, "avg_days": "39", "unfinished_gwh": "20",
         "overdue_gwh": "12", "severe_gwh": "5", "overdue_count": 24, "severe_count": 10,
         "max_days": 65,
         "steps": [{"name": "确认客户组织架构", "pending_gwh": "12", "max_days": 65},
                   {"name": "签保密协议", "pending_gwh": "3", "max_days": 20}],
         "top_customers": [{"customer": "S1 战略客户", "gwh": "6"},
                           {"customer": "S2 战略客户", "gwh": "4"},
                           {"customer": "K1 核心客户", "gwh": "2"}]},
        {"stage": "tech", "unfinished_count": 20, "avg_days": "14", "unfinished_gwh": "24.3",
         "overdue_gwh": "10.3", "severe_gwh": "3.8", "overdue_count": 24, "severe_count": 9,
         "max_days": 17,
         "steps": [{"name": "送样评审", "pending_gwh": "13.61", "max_days": 17},
                   {"name": "报价管理", "pending_gwh": "5", "max_days": 10}],
         "top_customers": [{"customer": "S2 战略客户", "gwh": "5"},
                           {"customer": "K1 核心客户", "gwh": "3"}]},
        {"stage": "quote", "unfinished_count": 10, "avg_days": "7", "unfinished_gwh": "10",
         "overdue_gwh": "5.6", "severe_gwh": "1.2", "overdue_count": 7, "severe_count": 2,
         "max_days": 15, "big_customer_overdue_count": 4, "big_customer_overdue_gwh": "4.7",
         "repeat_inquiry_count": 3, "repeat_inquiry_days": "11—15天",
         "reprice_count": 2, "reprice_amount_yuan": "30000000",
         "top_customers": [{"customer": "K2 重点客户", "gwh": "1.5"},
                           {"customer": "S1 战略客户", "gwh": "1.2"}]},
        {"stage": "solution", "unfinished_count": 22, "avg_days": "24", "unfinished_gwh": "21.7",
         "overdue_gwh": "9.7", "severe_gwh": "3.5", "overdue_count": 22, "severe_count": 8,
         "max_days": 37,
         "steps": [{"name": "质保协议", "pending_gwh": "13.45", "max_days": 37}],
         "top_customers": [{"customer": "K2 重点客户", "gwh": "7.26"},
                           {"customer": "S3 战略客户", "gwh": "3.73"},
                           {"customer": "K3 重点客户", "gwh": "2.46"}]},
        {"stage": "bid", "avg_days": "18", "unfinished_gwh": "0", "overdue_gwh": "0",
         "severe_gwh": "0", "overdue_count": 0, "severe_count": 0,
         "top_customers": [{"customer": "S1 战略客户", "gwh": "1.4"},
                           {"customer": "S2 战略客户", "gwh": "1.1"}]},
        {"stage": "contract", "unfinished_count": 10, "avg_days": "27", "unfinished_gwh": "20",
         "overdue_gwh": "14", "severe_gwh": "3", "overdue_count": 5, "severe_count": 2,
         "max_days": 45,
         "top10_steps": [{"name": "签署批量合同", "count": 4},
                         {"name": "创建SAP客户档案", "count": 3}],
         "top_customers": [{"customer": "S1 战略客户", "gwh": "7.5"},
                           {"customer": "S2 战略客户", "gwh": "5"}]},
    ]
    return {
        "source_revision": "test-v16", "viewpoint": viewpoint,
        "as_of": "2026-10-31", "captured_at": "2026-11-01T01:00:00+08:00",
        "filters": [{"identifierCode": "YWLN_D044",
                     "operator": {"code": "BETWEEN", "type": "DATE"},
                     "value": ["2026-01-01", "2026-12-31"], "valueType": "ABSOLUTE"}],
        "growth": {
            "forecast_gwh": "79.9", "annual_target_gwh": "91",
            "observations": [{"id": "g1", "dimension": "opportunity", "label": "预测电量缺口",
                              "value": "11.1", "unit": "GWh", "candidate_causes": ["C005"]}],
            "coverage_breakdown": [
                {"dimension": "department", "name": "AIDC产品部",
                 "annual_target_gwh": "10.84", "opportunity_forecast_gwh": "0.86"},
                {"dimension": "region", "name": "华东",
                 "annual_target_gwh": "17.97", "opportunity_forecast_gwh": "13.99"},
                {"dimension": "customer", "name": "S1 战略客户",
                 "annual_target_gwh": "10.84", "opportunity_forecast_gwh": "7.42"},
                {"dimension": "product", "name": "MB56",
                 "annual_target_gwh": "19.97", "opportunity_forecast_gwh": "15.69"},
            ],
            "launch": {"system_gwh": "9.588", "key_product_gwh": "33.558",
                       "new_product_gwh": "1.598", "scope_note": "系统类/重点产品/新产品范围"},
        },
        "conversion": {
            "current_avg_days": "97", "previous_avg_days": "88.9", "stages": stages,
            "bids": {"wins": 45, "losses": 47, "abandons": 5, "win_rate_pct": "48.91",
                     "win_rate_yoy_pp": "-11", "lost_gwh": "4.1", "abandoned_gwh": "1.1",
                     "loss_reasons": ["报价竞争力不足", "技术方案适配不足"],
                     "priority_projects": ["AIDC整站储能项目"]},
            "lost": lost, "unsigned_top": unsigned,
        },
        "customers": customers,
        "targets": {
            "overall": {"name": "合计", "sales_target_yuan": "9100000000",
                        "sales_actual_yuan": "7000000000", "sales_forecast_yuan": "8000000000",
                        "shipment_target_gwh": "50", "shipment_actual_gwh": "35",
                        "shipment_forecast_gwh": "42"},
            "breakdowns": [
                {"dimension": "department", "rows": [
                    {"name": "国内电力产品部", "sales_target_yuan": "5000000000",
                     "sales_actual_yuan": "3000000000", "sales_forecast_yuan": "4000000000",
                     "shipment_target_gwh": "30", "shipment_actual_gwh": "20",
                     "shipment_forecast_gwh": "24"},
                    {"name": "AIDC产品部", "sales_target_yuan": "1000000000",
                     "sales_actual_yuan": "100000000", "sales_forecast_yuan": "200000000",
                     "shipment_target_gwh": "10", "shipment_actual_gwh": "1",
                     "shipment_forecast_gwh": "2"},
                ]},
                {"dimension": "region", "rows": [
                    {"name": "华东", "sales_target_yuan": "4000000000",
                     "sales_actual_yuan": "2500000000", "sales_forecast_yuan": "3200000000"},
                    {"name": "美洲", "sales_target_yuan": "2000000000",
                     "sales_actual_yuan": "1000000000", "sales_forecast_yuan": "1200000000"},
                ]},
                {"dimension": "customer", "rows": [
                    {"name": "S1 战略客户", "sales_target_yuan": "3000000000",
                     "sales_actual_yuan": "1500000000", "sales_forecast_yuan": "2000000000"},
                    {"name": "S2 战略客户", "sales_target_yuan": "1000000000",
                     "sales_actual_yuan": "500000000", "sales_forecast_yuan": "800000000"},
                ]},
                {"dimension": "product", "rows": [
                    {"name": "MB56", "sales_target_yuan": "4000000000",
                     "sales_actual_yuan": "2000000000", "sales_forecast_yuan": "2600000000"},
                    {"name": "MB31", "sales_target_yuan": "2000000000",
                     "sales_actual_yuan": "1800000000", "sales_forecast_yuan": "1900000000"},
                ]},
            ],
        },
        "orders": orders,
        "shipments": shipments,
        "coordination": coordination,
        "delivery": {
            "sales_yuan": "4500000000", "previous_pending_yuan": "1900000000",
            "unshipped_orders": [
                {"order_id": f"DD-{i:02d}", "customer": "S1 战略客户", "name": f"订单{i}",
                 "region": "国内", "department": "国内电力产品部", "application": "储能",
                 "product_type": "PACK", "model": "MB31", "planned_mwh": "150",
                 "planned_date": "2026-09-15", "pending_yuan": "100000000",
                 "salesperson": "李强"}
                for i in range(3)
            ],
            "plan": plan,
        },
        "market_forecast": forecast,
        "market_shipments": market_months,
    }


@pytest.fixture(scope="module")
def definitions():
    return {view: load_definitions(WORKBOOK_DIR, view) for view in ("总裁视角", "产品部视角")}


@pytest.fixture(scope="module")
def publications(definitions):
    result = {}
    for viewpoint in ("总裁视角", "产品部视角"):
        evidence = ComponentEvidence.model_validate(_build_evidence(viewpoint))
        rows = build_publications(evidence, definitions[viewpoint])
        result[viewpoint] = rows
    return result


def _cards(rows):
    cards = {}
    for row in rows:
        key = row.request.cardId + (f"#{row.request.node.nodeId}" if row.request.node else "")
        cards[key] = row.data
    return cards


def test_both_viewpoints_generate_every_card_from_the_four_workbooks(publications):
    for viewpoint, rows in publications.items():
        card_ids = {row.request.cardId for row in rows}
        assert card_ids == set(CARD_REQUIREMENTS)
        node_rows = [row for row in rows if row.request.cardId == ANALYSIS_CARD_ID]
        assert {row.request.node.nodeId for row in node_rows} == {
            "2109840325158682625", "2109840573998350338", "2109840696539136002",
        }
        assert all(row.request.viewpoint.value == viewpoint for row in rows)
        assert all(row.request.filters[0].value == ["2026-01-01", "2026-12-31"]
                   for row in rows if row.request.cardId != "market-region-growth")
        forecast = next(row for row in rows if row.request.cardId == "market-region-growth")
        assert forecast.request.filters[0].value == ["2026-01-01", "2030-12-31"]
        assert all(row.data for row in rows)


def test_viewpoint_differences_are_limited_to_configured_dimensions(publications):
    ceo = _cards(publications["总裁视角"])
    product = _cards(publications["产品部视角"])
    ceo_opp = ceo["opportunity-order-delivery-analysis#2109840325158682625"]
    product_opp = product["opportunity-order-delivery-analysis#2109840325158682625"]
    ceo_target = next(item for item in ceo_opp["items"] if item["id"] == "target")
    product_target = next(item for item in product_opp["items"] if item["id"] == "target")
    assert ceo_target["analysis"][0]["label"] == "产品部"
    assert product_target["analysis"][0]["label"] == "销售部"
    ceo_coverage = next(item for item in ceo_opp["items"] if item["id"] == "coverage")
    product_coverage = next(item for item in product_opp["items"] if item["id"] == "coverage")
    assert "重要大客户目标" in ceo_coverage["analysis"][0]["detail"]
    assert "核心大客户目标" not in ceo_coverage["analysis"][0]["detail"]
    assert "核心大客户目标" in product_coverage["analysis"][0]["detail"]
    assert "产品线大客户目标" in product_coverage["analysis"][0]["detail"]
    ceo_mix = ceo["regional-sales-mix-summary"]["datasets"]["stacked-bar"]
    product_mix = product["regional-sales-mix-summary"]["datasets"]["stacked-bar"]
    assert tuple(item["identifierCode"] for item in ceo_mix["slots"]["valueAxis"]) == ("国内", "海外")
    assert tuple(item["identifierCode"] for item in product_mix["slots"]["valueAxis"]) == (
        "运营商销售部", "集成商销售部",
    )
    ceo_order = ceo["opportunity-order-delivery-analysis#2109840573998350338"]
    product_order = product["opportunity-order-delivery-analysis#2109840573998350338"]
    ceo_structure = next(item for item in ceo_order["items"] if item["id"] == "structure")
    product_structure = next(item for item in product_order["items"] if item["id"] == "structure")
    assert ceo_structure["analysis"][2]["label"] == "区域结构变化"
    assert product_structure["analysis"][2]["label"] == "销售部结构变化"
    assert "海外" in ceo["sales-shipment-summary"]["content"]
    assert "集成商销售部" in product["sales-shipment-summary"]["content"]
    ceo_growth = next(item for item in ceo["growth-insight"]["items"] if item["id"] == "opportunity")
    product_growth = next(item for item in product["growth-insight"]["items"] if item["id"] == "opportunity")
    assert "产品部中" in ceo_growth["rootCause"]
    assert "销售部中" in product_growth["rootCause"]
    ceo_customer = next(item for item in ceo["growth-insight"]["items"] if item["id"] == "customer")
    product_customer = next(item for item in product["growth-insight"]["items"] if item["id"] == "customer")
    assert ceo_customer["level"] == 2
    assert product_customer["level"] == 3
    ceo_key = ceo["key-customers-summary"]["datasets"]["table"]["rows"]
    product_key = product["key-customers-summary"]["datasets"]["table"]["rows"]
    assert {row["客户"] for row in ceo_key} == {"K2 重点客户"}
    assert {row["客户"] for row in product_key} == {"K1 核心客户", "K2 重点客户", "K3 重点客户"}
    # V1.6 总裁视角 row 4 adds "市占排名下降" as an L4 condition; 产品部视角 does not.
    ceo_market = next(item for item in ceo["growth-insight"]["items"] if item["id"] == "market")
    product_market = next(item for item in product["growth-insight"]["items"] if item["id"] == "market")
    assert ceo_market["level"] == 4
    assert product_market["level"] == 2


def test_rule_boundaries_follow_v16_thresholds(definitions):
    defs = definitions["总裁视角"]
    assert [rules.grade_coverage(defs, Decimal(v)) for v in ("120", "119.99", "100", "99.99", "87.8", "87.79")] == [
        1, 2, 2, 3, 3, 4,
    ]
    assert [rules.grade_customer_counts(defs, [v]) for v in (0, 1, 2, 3, 5, 6)] == [1, 2, 2, 3, 3, 4]
    assert [rules.grade_launch_key_product(defs, Decimal(v)) for v in ("80", "79.99", "50", "49.99", "40", "39.99")] == [
        1, 2, 2, 3, 3, 4,
    ]
    cycle_cases = [
        (Decimal("90"), Decimal("100"), 1), (Decimal("104.9"), Decimal("100"), 2),
        (Decimal("105"), Decimal("100"), 3), (Decimal("115"), Decimal("100"), 3),
        (Decimal("115.01"), Decimal("100"), 4),
    ]
    for current, previous, expected in cycle_cases:
        assert rules.grade_conversion_cycle(defs, current, previous)[0] == expected
    assert rules.grade_conversion_cycle(defs, Decimal("90"), Decimal("0")) == (None, None)
    assert [rules.grade_stage_overdue(defs, Decimal(a), Decimal(b)) for a, b in (
        ("19.99", "19.99"), ("20", "0"), ("30", "0"), ("40", "0"), ("40.01", "0"),
        ("0", "50"), ("0", "50.01"),
    )] == [1, 2, 3, 3, 4, 3, 4]
    assert [rules.grade_bid(defs, Decimal(rate), yoy) for rate, yoy in (
        (60, 0), (40, 0), (60, -9.9), (60, -10), (60, -20), (60, -20.1), (40, -15), (40, -25),
    )] == [1, 2, 2, 3, 3, 4, 3, 4]
    assert [rules.grade_target_attainment(defs, Decimal(v)) for v in ("100", "99.99", "95", "94.99", "85", "84.99")] == [
        1, 2, 2, 3, 3, 4,
    ]
    assert [rules.grade_asp_decline(defs, Decimal(v)) for v in ("-3", "4.99", "5", "9.99", "10", "20", "20.01")] == [
        1, 1, 2, 2, 3, 3, 4,
    ]
    assert [rules.grade_red_zone_share(defs, Decimal(v)) for v in ("4.99", "5", "9.99", "10", "20", "20.01")] == [
        1, 2, 2, 3, 3, 4,
    ]
    assert [rules.grade_structure_change(defs, Decimal(v)) for v in ("1.99", "2", "4.99", "5", "8", "8.01")] == [
        1, 2, 2, 3, 3, 4,
    ]
    assert [rules.grade_coordination(defs, Decimal(v)) for v in ("0.49", "0.5", "0.99", "1", "3", "3.01")] == [
        1, 2, 2, 3, 3, 4,
    ]
    assert [rules.grade_plan_deviation(defs, Decimal(v)) for v in ("0.99", "1", "2.99", "3", "5", "5.01")] == [
        1, 2, 2, 3, 3, 4,
    ]
    assert [rules.grade_revenue(defs, Decimal(v)) for v in ("4.99", "5", "9.99", "10", "20", "20.01")] == [
        1, 2, 2, 3, 3, 4,
    ]
    assert [rules.grade_region_market_growth(defs, Decimal(region), Decimal(global_))[0] for region, global_ in (
        (10, 10), (9.99, 10), (5, 10), (0, 10), (-0.01, 10),
    )] == [1, 2, 3, 3, 4]
    assert [rules.grade_market_share(defs, Decimal(v), gap) for v, gap in (
        ("0", False), ("-0.5", False), ("-1", False), ("-3", False), ("-3.01", False), ("0", True),
    )] == [1, 2, 3, 3, 4, 2]
    assert [rules.grade_global_market(defs, slowdown, share_drop, rank) for slowdown, share_drop, rank in (
        (-1, 0, False), (0, 0, False), (1.9, 0, False), (2, 0, False), (5, 0, False),
        (5.1, 0, False), (0, 0.9, False), (0, 1, False), (0, 3.01, False), (0, 0, True),
    )] == [1, 1, 2, 3, 3, 4, 2, 3, 4, 4]


def test_market_share_lists_top3_and_eve_when_eve_is_outside_top3(definitions):
    evidence = _build_evidence("总裁视角")
    vendors = {
        "宁德时代": "30", "厦门海辰": "15", "中创新航": "18",
        "EVE": "8", "楚能新能源": "5",
    }
    evidence["market_shipments"] = [
        {"month": month, "global_gwh": "100", "vendor_gwh": vendors} for month in MONTHS
    ]
    rows = build_publications(
        ComponentEvidence.model_validate(evidence), definitions["总裁视角"],
    )
    share = next(row for row in rows if row.request.cardId == "market-share")
    grouped = share.data["datasets"]["grouped-line"]
    assert {row["厂商"] for row in grouped["rows"]} == {"宁德时代", "厦门海辰", "中创新航", "EVE"}
    pivot = share.data["datasets"]["pivotTable"]
    assert {row["厂商"] for row in pivot["rows"]} == {
        "全球", "宁德时代", "厦门海辰", "中创新航", "EVE",
    }
    assert "EVE 不在累计出货 TOP3" in share.data["content"]
    assert "EVE" in share.data["content"]


def test_growth_launch_and_customer_levels_are_computed_or_left_ungraded():
    definitions = load_definitions(WORKBOOK_DIR, "总裁视角")
    evidence = _build_evidence("产品部视角")
    evidence["growth"]["launch"] = {
        "system_gwh": "16", "key_product_gwh": "34", "new_product_gwh": "4",
    }
    rows = _cards(build_publications(ComponentEvidence.model_validate(evidence), definitions))
    launch = next(item for item in rows["growth-insight"]["items"] if item["id"] == "launch")
    assert launch["level"] == 3
    # Only 系统类/新产品 breach their suggestion lines and have no documented
    # L1-L4 bands: the level must not be fabricated.
    evidence["growth"]["launch"] = {
        "system_gwh": "8", "key_product_gwh": "60", "new_product_gwh": "4",
        "scope_note": "范围说明",
    }
    rows = _cards(build_publications(ComponentEvidence.model_validate(evidence), definitions))
    launch = next(item for item in rows["growth-insight"]["items"] if item["id"] == "launch")
    assert "level" not in launch
    assert "系统类" in launch["risk"] and "待业务补充" in launch["risk"]
    customer = next(item for item in rows["growth-insight"]["items"] if item["id"] == "customer")
    assert customer["level"] == 3
    assert "目标差距较大的客户" in customer["rootCause"]
    assert "GWh" in customer["rootCause"] and "1000.00 GWh" not in customer["rootCause"]


def test_conversion_cards_cover_six_stages_and_loss_details(definitions):
    evidence = _build_evidence("总裁视角")
    rows = _cards(build_publications(ComponentEvidence.model_validate(evidence), definitions["总裁视角"]))
    insight = rows["conversion-insight"]["items"]
    assert [item["id"] for item in insight] == [
        "opp-acquire", "tech-exchange", "quote", "solution-push", "bid", "contract-sign",
    ]
    assert all(item["templateId"] for item in insight)
    contract = insight[-1]
    assert "level" not in contract and contract["levelLabel"] == "待评估"
    quote = insight[2]
    assert "大客户超期报价 4 单" in quote["rootCause"]
    assert "重复询价" in quote["rootCause"]
    details = rows["opportunity-conversion-details"]["rows"]
    assert [row["阶段"] for row in details] == ["商机获取", "技术交流", "方案推动", "报价", "投标", "合同签订"]
    loss = rows["opportunity-loss-details"]
    assert {row["丢单时所在阶段"] for row in loss["rows"]} == {
        "商机获取", "报价", "投标", "批量交付",
    }
    all_reasons = "".join(row["丢单原因"] for row in loss["rows"])
    assert "价格原因" in all_reasons and "交付原因" in all_reasons
    node = rows["opportunity-order-delivery-analysis#2109840325158682625"]
    conversion = next(item for item in node["items"] if item["id"] == "conversion")
    detail_text = " ".join(entry["detail"] for entry in conversion["analysis"])
    assert "丢单 TOP3" in detail_text and "前 2 个" not in detail_text
    assert "前 10 个合计" in detail_text or "前 10 个" in detail_text


def test_conversion_severe_only_is_not_graded(definitions):
    evidence = _build_evidence("产品部视角")
    evidence["conversion"]["current_avg_days"] = "80"
    evidence["conversion"]["previous_avg_days"] = "90"
    evidence["conversion"]["bids"] = None
    evidence["conversion"]["lost"] = None
    rows = _cards(build_publications(ComponentEvidence.model_validate(evidence), definitions["产品部视角"]))
    assert "待评估" in rows["conversion-summary"]["content"]
    assert "严重超期" in rows["conversion-summary"]["content"]
    node = rows["opportunity-order-delivery-analysis#2109840325158682625"]
    conversion = next(item for item in node["items"] if item["id"] == "conversion")
    assert "level" not in conversion


def test_customer_summaries_keep_tabs_separate_and_empty_state(definitions):
    evidence = _build_evidence("总裁视角")
    rows = _cards(build_publications(ComponentEvidence.model_validate(evidence), definitions["总裁视角"]))
    strategic_rows = rows["strategic-customers-summary"]["datasets"]["table"]["rows"]
    assert {row["客户"] for row in strategic_rows} == {"S1 战略客户", "S2 战略客户", "S3 战略客户"}
    key_rows = rows["key-customers-summary"]["datasets"]["table"]["rows"]
    assert {row["客户"] for row in key_rows} == {"K2 重点客户"}
    no_rows = rows["no-opportunity-summary"]["datasets"]["table"]["rows"]
    assert [row["客户"] for row in no_rows] == ["S2 战略客户"]
    assert "缺口优先关注" in rows["strategic-customers-summary"]["content"]
    evidence["customers"] = []
    rows = _cards(build_publications(ComponentEvidence.model_validate(evidence), definitions["总裁视角"]))
    for card_id in ("strategic-customers-summary", "key-customers-summary", "no-opportunity-summary"):
        assert rows[card_id]["content"] == "当前筛选下暂无客户明细"
        assert rows[card_id]["datasets"]["table"]["rows"] == []


def test_orders_structure_and_delivery_follow_v16_directions(definitions):
    evidence = _build_evidence("总裁视角")
    rows = _cards(build_publications(ComponentEvidence.model_validate(evidence), definitions["总裁视角"]))
    average = rows["average-price-trend"]
    assert len(average["datasets"]["line"]["rows"]) == 10
    assert "LF100L 降 20.0%" in average["content"]
    product_mix = rows["product-mix-summary"]["datasets"]["stacked-bar"]
    assert len(product_mix["rows"]) == 10
    assert [row["月份"] for row in product_mix["rows"]] == [f"截至{m}月" for m in range(1, 11)]
    assert product_mix["rows"][0]["月份"] == "截至1月"
    assert "电芯" in rows["product-mix-summary"]["content"]
    plan_summary = rows["plan-deviation-summary"]["datasets"]["pivotTable"]
    assert len(plan_summary["rows"]) == 10
    capacity = rows["capacity-deviation-summary"]
    assert "受影响最大" in capacity["content"]
    recognition = rows["recognition-unplanned-ship"]
    assert "计划内减量月均" in recognition["content"]
    assert "计划外增量月均" in recognition["content"]
    assert "较上期下降" in recognition["content"]
    plan = rows["plan-deviation"]
    assert "计划偏差率" in plan["content"] and "月均" in plan["content"]
    order_node = rows["opportunity-order-delivery-analysis#2109840573998350338"]
    price = next(item for item in order_node["items"] if item["id"] == "price")
    assert {entry["label"] for entry in price["analysis"]} == {"产品售价", "红区订单", "大客户量价"}
    structure = next(item for item in order_node["items"] if item["id"] == "structure")
    assert len(structure["analysis"]) == 3
    delivery_node = rows["opportunity-order-delivery-analysis#2109840696539136002"]
    assert {item["id"] for item in delivery_node["items"]} == {"coordination", "recognition"}


def test_sales_shipment_overview_and_risk_cards_use_computed_levels(definitions):
    evidence = _build_evidence("总裁视角")
    rows = _cards(build_publications(ComponentEvidence.model_validate(evidence), definitions["总裁视角"]))
    overview = {item["id"]: item for item in rows["overview-risks"]["items"]}
    assert overview["growth"]["formattedValue"] == "87.8"
    assert overview["conversion"]["formattedValue"] == "97"
    assert overview["profit"]["formattedValue"] == "--"
    assert overview["profit"]["title"] == "盈利风险（待开发）"
    assert overview["profit"]["metricLabel"] == "毛利率连续下降"
    assert overview["fulfillment"]["formattedValue"] == "--"
    assert overview["cash"]["formattedValue"] == "--"
    summary = rows["sales-shipment-summary"]["content"]
    assert "【商机】" in summary and "【订单】" in summary and "【交付】" in summary
    assert "商机预测 79.9 GWh" in summary
    node = rows["opportunity-order-delivery-analysis#2109840325158682625"]
    coverage = next(item for item in node["items"] if item["id"] == "coverage")
    assert coverage["level"] == 3
    assert "客户分级" in {entry["label"] for entry in coverage["analysis"]}
    assert "客户突破" in {entry["label"] for entry in coverage["analysis"]}


def test_invalid_evidence_is_rejected_before_publication():
    evidence = _build_evidence("总裁视角")
    evidence["conversion"]["stages"][0]["severe_gwh"] = "99"
    with pytest.raises(ValidationError):
        ComponentEvidence.model_validate(evidence)
    evidence = _build_evidence("总裁视角")
    evidence["customers"].append(evidence["customers"][0])
    with pytest.raises(ValidationError):
        ComponentEvidence.model_validate(evidence)
    evidence = _build_evidence("总裁视角")
    evidence["orders"][0]["red_zone"] = True
    with pytest.raises(ValidationError):
        ComponentEvidence.model_validate(evidence)
    evidence = _build_evidence("总裁视角")
    evidence["coordination"] = evidence["coordination"][:2]
    with pytest.raises(ValidationError):
        ComponentEvidence.model_validate(evidence)


def test_both_workbooks_supply_analysis_directions_for_every_requirement():
    for viewpoint in ("总裁视角", "产品部视角"):
        definitions = load_definitions(WORKBOOK_DIR, viewpoint)
        for code in {code for codes in CARD_REQUIREMENTS.values() for code in codes}:
            assert definitions.analysis_directions(code), f"{viewpoint} {code} 缺少 AI 分析方向"
        assert len(definitions.risks) >= 20
        assert len(definitions.causes) >= 60
        assert len(definitions.rules) >= 80
