"""Overview and risk-analysis composition cards (OV-01, OPP-01/02, node cards)."""
from __future__ import annotations

from decimal import Decimal

from .component_contract import ANALYSIS_CARD_ID, LEGACY_ANALYSIS_NODES
from .component_customers import tier_breakdown
from .component_evidence import ComponentEvidence
from .component_format import pct
from .component_rules import (
    grade_coverage, grade_target_attainment, level_label, verdict,
)
from .component_workbooks import WorkbookDefinitions

ANALYSIS_TEMPLATE_IDS = {
    "target": "2127294253386399745",
    "coverage": "2127294298512916481",
    "conversion": "2127294376489222145",
    "price": "2127294570450616322",
    "structure": "2127294461654564866",
    "coordination": "2127294667360010241",
    "recognition": "2127294779075297281",
}
DIMENSION_LABELS = {
    "department": "产品部",
    "region": "区域",
    "customer": "客户",
    "product": "产品型号",
}
DIMENSION_ORDER = ("department", "region", "customer", "product")
SCALE = Decimal(100_000_000)


def _target_values(row) -> dict:
    sales_numerator = row.sales_forecast_yuan if row.sales_forecast_yuan is not None else row.sales_actual_yuan
    sales_basis = "预测" if row.sales_forecast_yuan is not None else ("实绩" if row.sales_actual_yuan is not None else None)
    sales_actual = row.sales_actual_yuan if row.sales_actual_yuan is not None else row.sales_forecast_yuan
    ship_numerator = row.shipment_forecast_gwh if row.shipment_forecast_gwh is not None else row.shipment_actual_gwh
    ship_basis = "预测" if row.shipment_forecast_gwh is not None else ("实绩" if row.shipment_actual_gwh is not None else None)
    ship_actual = row.shipment_actual_gwh if row.shipment_actual_gwh is not None else row.shipment_forecast_gwh
    return {
        "sales_target": row.sales_target_yuan,
        "sales_forecast": row.sales_forecast_yuan,
        "sales_actual": row.sales_actual_yuan,
        "sales_numerator": sales_numerator,
        "sales_basis": sales_basis,
        "sales_attainment": pct(sales_numerator, row.sales_target_yuan) if sales_numerator is not None else None,
        "sales_gap": (row.sales_target_yuan - sales_actual) if sales_actual is not None else None,
        "sales_forecast_gap": (
            row.sales_target_yuan - row.sales_forecast_yuan
            if row.sales_forecast_yuan is not None else None
        ),
        "ship_target": row.shipment_target_gwh,
        "ship_forecast": row.shipment_forecast_gwh,
        "ship_actual": row.shipment_actual_gwh,
        "ship_numerator": ship_numerator,
        "ship_basis": ship_basis,
        "ship_attainment": pct(ship_numerator, row.shipment_target_gwh) if ship_numerator is not None else None,
        "ship_gap": (row.shipment_target_gwh - ship_actual) if (row.shipment_target_gwh is not None and ship_actual is not None) else None,
        "ship_forecast_gap": (
            row.shipment_target_gwh - row.shipment_forecast_gwh
            if (row.shipment_target_gwh is not None and row.shipment_forecast_gwh is not None) else None
        ),
    }


def target_facts(evidence: ComponentEvidence, definitions: WorkbookDefinitions, viewpoint: str) -> dict:
    targets = evidence.targets
    if targets is None:
        return {}
    overall = _target_values(targets.overall)
    levels = []
    if definitions is not None and "R012" in definitions.rules:
        for value in (overall["sales_attainment"], overall["ship_attainment"]):
            level = grade_target_attainment(definitions, value)
            if level is not None:
                levels.append(level)
    level = max(levels) if levels else None
    metric_parts = []
    if overall["sales_gap"] is not None:
        metric_parts.append(
            f"销售额差距 {overall['sales_gap'] / SCALE:.1f} 亿元"
            + (f"（达成率 {overall['sales_attainment']:.1f}%）"
               if overall["sales_attainment"] is not None else "")
        )
    else:
        metric_parts.append("销售额差距待评估")
    if overall["ship_gap"] is not None:
        metric_parts.append(
            f"出货差距 {overall['ship_gap']:.1f} GWh"
            + (f"（达成率 {overall['ship_attainment']:.1f}%）"
               if overall["ship_attainment"] is not None else "")
        )
    else:
        metric_parts.append("出货差距待评估")
    breakdown_map = {row.dimension: row for row in targets.breakdowns}
    analysis = []
    for dimension in DIMENSION_ORDER:
        label = "销售部" if (dimension == "department" and viewpoint == "产品部视角") else DIMENSION_LABELS[dimension]
        breakdown = breakdown_map.get(dimension)
        if breakdown is None or not breakdown.rows:
            analysis.append({"label": label, "detail": "暂无该维度拆分数据。"})
            continue
        rows = []
        for row in breakdown.rows:
            values = _target_values(row)
            if values["sales_gap"] is None and values["ship_gap"] is None:
                continue
            gap = values["sales_gap"] if values["sales_gap"] is not None else (values["ship_gap"] or Decimal(0))
            attainment = values["sales_attainment"] if values["sales_attainment"] is not None else values["ship_attainment"]
            rows.append({
                "name": row.name, "gap": gap, "attainment": attainment,
                "sales_gap": values["sales_gap"], "ship_gap": values["ship_gap"],
            })
        if not rows:
            analysis.append({"label": label, "detail": "该维度缺少目标或实绩数据。"})
            continue
        top_gap = max(rows, key=lambda item: (item["gap"], item["name"]))
        with_rate = [item for item in rows if item["attainment"] is not None]
        low_rate = min(with_rate, key=lambda item: (item["attainment"], item["name"])) if with_rate else None
        gap_text = f"{top_gap['name']}差距最大（{top_gap['gap'] / SCALE:.1f} 亿元"
        if top_gap["attainment"] is not None:
            gap_text += f"，达成率 {top_gap['attainment']:.1f}%"
        gap_text += "）"
        if low_rate is not None and low_rate["name"] != top_gap["name"]:
            gap_text += f"，{low_rate['name']}达成率最低（{low_rate['attainment']:.1f}%）"
        analysis.append({"label": label, "detail": gap_text + "。"})
    item = {
        "id": "target",
        "title": "目标达成风险",
        "level": level,
        "levelLabel": level_label(level),
        "confidence": "待评估",
        "metric": "，".join(metric_parts) + "。",
        "analysis": analysis,
    }
    return {"level": level, "overall": overall, "item": item}


def coverage_facts(
    evidence: ComponentEvidence,
    growth_result: dict | None,
    definitions: WorkbookDefinitions,
    viewpoint: str,
) -> dict:
    if evidence.growth is not None:
        forecast = evidence.growth.forecast_gwh
        target = evidence.growth.annual_target_gwh
    elif evidence.customers is not None:
        forecast = sum(
            (row.signed_forecast_mwh + row.unsigned_forecast_mwh for row in evidence.customers),
            Decimal(0),
        ) / 1000
        target = sum((row.target_mwh for row in evidence.customers), Decimal(0)) / 1000
    else:
        return {}
    coverage = pct(forecast, target)
    level = None
    if definitions is not None and "R017" in definitions.rules and "R054" in definitions.rules:
        level = grade_coverage(definitions, coverage)
    elif growth_result is not None:
        level = growth_result.get("level")
    if coverage is not None:
        metric_text = (
            f"商机预测 {forecast:.1f} GWh，仅覆盖年度目标 {coverage:.1f}%（建议值：120%）"
            if coverage < 120 else
            f"商机预测 {forecast:.1f} GWh，覆盖年度目标 {coverage:.1f}%（达到建议值 120%）"
        )
    else:
        metric_text = f"商机预测 {forecast:.1f} GWh，年度目标为零，覆盖率待评估"
    customers = evidence.customers or []
    if viewpoint == "产品部视角":
        tiers = ["战略大客户", "核心大客户", "重要大客户", "产品线大客户"]
    else:
        tiers = ["战略大客户", "重要大客户"]
    breakdown = tier_breakdown(customers, tiers)
    if breakdown:
        tier_parts = []
        for row in breakdown:
            coverage_text = f"{row['coverage']:.1f}%" if row["coverage"] is not None else "—"
            tier_parts.append(
                f"{row['tier']}目标 {row['target'] / 1000:.2f} GWh，商机总预测 "
                f"{row['forecast'] / 1000:.2f} GWh，覆盖率 {coverage_text}，"
                f"差距 {row['gap'] / 1000:.2f} GWh"
            )
        tier_text = "；".join(tier_parts)
        breakthrough = "；".join(
            f"{row['tier']}无预测 {row['no_forecast']} 家、有商机未签署 {row['unsigned_exists']} 家"
            for row in breakdown
        )
        # Only include customers matching the requested display tiers via original tier text.
        from .component_customers import tier_match
        matched = [row for row in customers if any(tier_match(row.tier, tier) for tier in tiers)]
        top_gap = sorted(
            matched, key=lambda row: (-(row.target_mwh - row.total_forecast_mwh), row.customer),
        )[:3]
        if top_gap:
            tier_text += "；缺口最大的客户：" + "、".join(
                f"{row.customer}（{(row.target_mwh - row.total_forecast_mwh) / 1000:.2f} GWh）"
                for row in top_gap
            )
        analysis = [
            {"label": "客户分级", "detail": tier_text + "。"},
            {"label": "客户突破", "detail": breakthrough + "。"},
        ]
    else:
        analysis = [
            {"label": "客户分级", "detail": "缺少客户清单证据，无法按客户等级拆解。"},
            {"label": "客户突破", "detail": "缺少客户清单证据，无法统计无预测及未签署客户数。"},
        ]
    item = {
        "id": "coverage",
        "title": "商机覆盖风险",
        "level": level,
        "levelLabel": level_label(level),
        "confidence": "待评估",
        "metric": metric_text,
        "analysis": analysis,
    }
    return {
        "level": level, "coverage": coverage, "forecast": forecast, "target": target,
        "gap": target - forecast, "item": item,
    }


def _overview_risks(evidence, growth_result, conversion_result, coverage) -> dict:
    growth_level = growth_result.get("level") if growth_result else None
    items = []
    if evidence.growth is not None and growth_result is not None:
        coverage_value = growth_result.get("coverage")
        if coverage_value is not None:
            note = (
                f"有效商机预测 {growth_result['forecast_gwh']:.1f} GWh，"
                f"覆盖年度目标 {coverage_value:.1f}%。建议值 120%。"
                f"风险等级 {level_label(growth_level)}。"
            )
            formatted = f"{coverage_value:.1f}"
            unit = "%"
        else:
            formatted, unit = "待评估", ""
            note = "年度出货目标为零，覆盖率待评估。"
        items.append({
            "id": "growth", "title": "增长风险",
            "formattedValue": formatted, "unit": unit,
            "metricLabel": "有效商机覆盖率", "note": note,
            "footerLinkLabel": "查看风险分析",
            "targetUrl": "/dashboard/release/2127702380372000769?pure=true",
        })
    else:
        items.append({
            "id": "growth", "title": "增长风险",
            "formattedValue": "待评估", "unit": "",
            "metricLabel": "有效商机覆盖率", "note": "缺少有效商机覆盖证据。",
            "footerLinkLabel": "查看风险分析",
            "targetUrl": "/dashboard/release/2127702380372000769?pure=true",
        })
    if conversion_result:
        current = conversion_result.get("current_avg_days")
        change = conversion_result.get("change_pct")
        acquire = conversion_result["stage_results"].get("acquire")
        severe_gwh = acquire["stats"].severe_gwh if acquire else Decimal(0)
        note_parts = []
        if change is not None:
            note_parts.append(f"同比{'增加' if change > 0 else '下降' if change < 0 else '持平'} {abs(change):.1f}%")
        note_parts.append(f"商机获取严重超期 {severe_gwh:.1f} GWh")
        note_parts.append(f"风险等级 {level_label(conversion_result.get('overall_level'))}")
        items.append({
            "id": "conversion", "title": "转化风险",
            "formattedValue": f"{current:.0f}" if current is not None else "待评估",
            "unit": "天" if current is not None else "",
            "metricLabel": "平均转化周期",
            "note": "；".join(note_parts) + "。",
            "footerLinkLabel": "查看风险分析",
            "targetUrl": "/dashboard/release/2127702524114993154?pure=true",
        })
    else:
        items.append({
            "id": "conversion", "title": "转化风险",
            "formattedValue": "待评估", "unit": "",
            "metricLabel": "平均转化周期", "note": "缺少平均转化周期证据。",
            "footerLinkLabel": "查看风险分析",
            "targetUrl": "/dashboard/release/2127702524114993154?pure=true",
        })
    # These three risks are not part of V1.6 yet, but the dashboard expects the
    # placeholder cards with metric labels and "--" values so it can render
    # them instead of dropping the items.  Keep the same fields as the rich
    # prototype rows (empty-filter scope).
    items.extend([
        {"id": "profit", "title": "盈利风险（待开发）", "formattedValue": "--", "unit": "%",
         "metricLabel": "毛利率连续下降",
         "note": "8—10月毛利率 --%→--%→--%；红区报价占比 --%，环比上升 --个百分点。"},
        {"id": "fulfillment", "title": "履约风险（待开发）", "formattedValue": "--", "unit": "%",
         "metricLabel": "发货计划达成率",
         "note": "建议值：--%；10月计划外发货占比 --%（建议值：--%）。"},
        {"id": "cash", "title": "现金风险（待开发）", "formattedValue": "--", "unit": "亿元",
         "metricLabel": "应收账款金额",
         "note": "环比增加 --%，已逾期未核销占比 --%。"},
    ])
    return {"items": items}


def _sales_shipment_summary(
    evidence: ComponentEvidence,
    growth_result: dict | None,
    conversion_result: dict | None,
    target_result: dict | None,
    coverage_result: dict | None,
    price_result: dict | None,
    structure_result: dict | None,
    coordination_result: dict | None,
    delivery_result: dict | None,
) -> str | None:
    lines = []
    opportunity_parts = []
    if target_result:
        overall = target_result["overall"]
        if overall["sales_gap"] is not None:
            opportunity_parts.append(f"销售额差距 {overall['sales_gap'] / SCALE:.1f} 亿元")
        if overall["ship_gap"] is not None:
            opportunity_parts.append(f"出货差距 {overall['ship_gap']:.1f} GWh")
    if coverage_result:
        coverage = coverage_result["coverage"]
        if coverage is not None:
            opportunity_parts.append(
                f"商机预测 {coverage_result['forecast']:.1f} GWh，仅覆盖年度目标 {coverage:.1f}%（建议值：120%）"
                if coverage < 120 else
                f"商机预测 {coverage_result['forecast']:.1f} GWh，覆盖年度目标 {coverage:.1f}%"
            )
    if conversion_result:
        current = conversion_result.get("current_avg_days")
        change = conversion_result.get("change_pct")
        if current is not None:
            piece = f"商机转化订单平均周期 {current:.1f} 天"
            if change is not None:
                piece += f"（同比 {change:+.1f}%）"
            opportunity_parts.append(piece)
    if opportunity_parts:
        lines.append("【商机】" + "；".join(opportunity_parts) + "。")

    order_parts = []
    if price_result:
        if price_result.get("product_decline") is not None:
            decline = price_result["product_decline"]
            order_parts.append(
                f"产品平均售价较基期{'下降' if decline >= 0 else '上升'} {abs(decline):.1f}%"
            )
        if price_result.get("latest_red_share") is not None:
            order_parts.append(f"红区订单电量占比 {price_result['latest_red_share']:.1f}%")
    if structure_result:
        product = structure_result["dimensions"].get("product")
        customer = structure_result["dimensions"].get("customer")
        org_key = "department" if evidence.viewpoint == "产品部视角" else "region"
        org = structure_result["dimensions"].get(org_key)
        if product:
            last = product["last_shares"]
            order_parts.append(
                f"本年累计发货中，电芯占比 {last.get('电芯', Decimal(0)):.1f}%，"
                f"PACK 占比 {last.get('PACK', Decimal(0)):.1f}%"
            )
        if customer:
            subject = "重点客户" if evidence.viewpoint == "产品部视角" else "战略客户"
            order_parts.append(f"{subject}占比 {customer['last_shares'].get(subject, Decimal(0)):.1f}%")
        if org:
            label = "销售部" if evidence.viewpoint == "产品部视角" else "海外"
            if evidence.viewpoint == "产品部视角":
                item = org["last_shares"].get("集成商销售部")
                if item is not None:
                    order_parts.append(f"集成商销售部占比 {item:.1f}%")
            elif "海外" in org["last_shares"]:
                order_parts.append(f"海外占比 {org['last_shares']['海外']:.1f}%")
    if order_parts:
        lines.append("【订单】" + "；".join(order_parts) + "。")

    delivery_parts = []
    if coordination_result:
        gap = coordination_result.get("order_gap_total")
        if gap is not None:
            delivery_parts.append(
                f"本年度累计实际订单电量比销售预测{'少' if gap >= 0 else '多'} {abs(gap):.1f} GWh"
            )
        cap_gap = coordination_result.get("capacity_gap_total")
        if cap_gap is not None:
            delivery_parts.append(
                f"产能分配比销售预测{'少' if cap_gap >= 0 else '多'} {abs(cap_gap):.1f} GWh"
            )
    if delivery_result:
        pending = delivery_result.get("pending_yuan")
        if pending is not None:
            delivery_parts.append(
                f"{pending / SCALE:.2f} 亿元待确认（{delivery_result.get('order_count', 0)} 笔订单）"
            )
    if delivery_parts:
        lines.append("【交付】" + "；".join(delivery_parts) + "。")
    if not lines:
        return None
    return "\n".join(lines)


def build_overview(
    evidence: ComponentEvidence,
    definitions: WorkbookDefinitions,
    results: dict,
) -> list[tuple[str, str, dict, str | None]]:
    publications: list[tuple[str, str, dict, str | None]] = []
    growth_result = results.get("growth")
    conversion_result = results.get("conversion")
    target_result = target_facts(evidence, definitions, evidence.viewpoint) if evidence.targets else None
    coverage_result = (
        coverage_facts(evidence, growth_result, definitions, evidence.viewpoint)
        if (evidence.growth is not None or evidence.customers is not None) else None
    )
    price_result = results.get("price")
    structure_result = results.get("structure")
    coordination_result = results.get("coordination")
    delivery_result = results.get("delivery")

    # overview-risks
    if growth_result is not None or conversion_result is not None:
        publications.append((
            "overview-risks", "ai-risk-cards",
            _overview_risks(evidence, growth_result, conversion_result, coverage_result), None,
        ))

    # sales-shipment-summary (OV-01)
    summary = _sales_shipment_summary(
        evidence, growth_result, conversion_result, target_result, coverage_result,
        price_result, structure_result, coordination_result, delivery_result,
    )
    if summary:
        publications.append((
            "sales-shipment-summary", "ai-summary-card",
            {"title": "AI 总结", "content": summary}, None,
        ))

    # Node cards: 商机/订单/交付各自组装已有 item。
    def with_template(item: dict | None) -> dict | None:
        if item is None:
            return None
        return {**item, "templateId": ANALYSIS_TEMPLATE_IDS[item["id"]]}

    challenge_items = []
    if target_result and target_result.get("item"):
        challenge_items.append(with_template(target_result["item"]))
    if coverage_result and coverage_result.get("item"):
        challenge_items.append(with_template(coverage_result["item"]))
    if conversion_result and conversion_result.get("item"):
        challenge_items.append(with_template(_conversion_node_item(conversion_result)))

    order_items = []
    if results.get("price_item"):
        order_items.append(with_template(results["price_item"]))
    if results.get("structure_item"):
        order_items.append(with_template(results["structure_item"]))

    delivery_items = []
    if coordination_result and coordination_result.get("item"):
        delivery_items.append(with_template(coordination_result["item"]))
    if delivery_result and delivery_result.get("item"):
        delivery_items.append(with_template(delivery_result["item"]))

    for alias, items in (
        ("opportunity-analysis", challenge_items),
        ("order-analysis", order_items),
        ("delivery-analysis", delivery_items),
    ):
        if not items:
            continue
        node_id, _ = LEGACY_ANALYSIS_NODES[alias]
        publications.append((
            ANALYSIS_CARD_ID, "ai-risk-analysis-cards", {"items": items}, node_id,
        ))
    return publications


def _conversion_node_item(conversion_result: dict) -> dict:
    item = conversion_result["item"]
    data = {
        "id": "conversion",
        "title": "商机转化风险",
        "levelLabel": item["levelLabel"],
        "confidence": "待评估",
        "metric": item["metric"],
        "analysis": item["analysis"],
    }
    if item["level"] is not None:
        data["level"] = item["level"]
    return data
