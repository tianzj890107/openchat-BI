"""Customer target / opportunity coverage cards (HOME-01 customer, OPP-02)."""
from __future__ import annotations

from decimal import Decimal
from typing import TYPE_CHECKING

from .component_evidence import CustomerRow
from .component_format import KEY_TIERS, STRATEGIC_TIERS, big_tier, cell, pct, reason_hints
from .component_rules import grade_customer_counts

if TYPE_CHECKING:
    from .component_workbooks import WorkbookDefinitions


def _gap(row: CustomerRow) -> Decimal:
    return row.target_mwh - row.total_forecast_mwh


def _coverage(row: CustomerRow) -> Decimal | None:
    return pct(row.total_forecast_mwh, row.target_mwh)


def customer_rows(customers: list[CustomerRow]) -> list[dict]:
    return [
        {
            "客户": row.customer,
            "客户分级": row.tier,
            "规划目标(MWh)": cell(row.target_mwh, "MWh"),
            "已签单商机预测(MWh)": cell(row.signed_forecast_mwh, "MWh"),
            "未签单商机预测(MWh)": cell(row.unsigned_forecast_mwh, "MWh"),
            "商机预测合计(MWh)": cell(row.total_forecast_mwh, "MWh"),
            "目标差距(MWh)": cell(_gap(row), "MWh"),
            "覆盖率": cell(_coverage(row), "%"),
            "已下单(MWh)": cell(row.ordered_mwh, "MWh"),
            "订单缺口(MWh)": cell(row.target_mwh - row.ordered_mwh, "MWh"),
            "销售代表": row.salesperson,
            "风险提示": "本年无预测" if row.no_forecast else ("有商机未签署" if row.unsigned_exists else ""),
            "商机列表": [
                {
                    "商机 ID": item.opportunity_id,
                    "客户": row.customer,
                    "项目名称": item.name,
                    "所属销售中心": item.sales_center,
                    "产品类型": item.product_type,
                    "电芯型号": item.model,
                    "本年预测电量（MWh）": cell(item.forecast_mwh, "MWh"),
                    "本年预测金额（万元）": cell(item.forecast_wan_yuan, "万元"),
                    "所处阶段": item.stage,
                    "销售代表": item.salesperson or row.salesperson,
                    "已签单": "是" if item.signed else "否",
                }
                for item in row.opportunities
            ],
        }
        for row in customers
    ]


def _summary_content(customers: list[CustomerRow]) -> str:
    if not customers:
        return "当前筛选下暂无客户明细"
    target = sum((row.target_mwh for row in customers), Decimal(0))
    forecast = sum((row.total_forecast_mwh for row in customers), Decimal(0))
    unsigned = sum((row.unsigned_forecast_mwh for row in customers), Decimal(0))
    gap = target - forecast
    cov = pct(forecast, target)
    no_forecast = sum(1 for row in customers if row.no_forecast)
    top3 = sorted(customers, key=lambda row: (-_gap(row), row.customer))[:3]
    top3 = [row for row in top3 if _gap(row) > 0]
    content = (
        f"当前筛选共 **{len(customers)} 家**客户，目标 **{target:,.0f} MWh**，"
        f"商机预测 **{forecast:,.0f} MWh**，覆盖率 **{cov:.1f}%**。"
    ) if cov is not None else (
        f"当前筛选共 **{len(customers)} 家**客户，目标 **0 MWh**，"
        f"商机预测 **{forecast:,.0f} MWh**，覆盖率 **—**。"
    )
    content += f"预测缺口 **{gap:,.0f} MWh**。\n**{no_forecast} 家**本年无预测。"
    if top3:
        content += "缺口优先关注 " + "、".join(
            f"{row.customer}（{_gap(row):,.0f} MWh）" for row in top3
        ) + "。"
    content += (
        f"未签单商机预测合计 **{unsigned:,.0f} MWh**，"
        "可逐项跟进合同签署进度。"
    )
    return content


def customer_summary_data(customers: list[CustomerRow]) -> dict:
    ordered = sorted(customers, key=lambda row: (-_gap(row), row.customer))[:10]
    return {
        "title": "AI 总结",
        "content": _summary_content(customers),
        "datasets": {"table": {"rows": customer_rows(ordered)}},
    }


def build_customer_summaries(
    customers: list[CustomerRow],
    viewpoint: str = "总裁视角",
) -> list[tuple[str, str, dict]]:
    strategic = [row for row in customers if row.tier in STRATEGIC_TIERS]
    if viewpoint == "总裁视角":
        key_tiers = {"重要大客户", "重点客户"}
    else:
        key_tiers = KEY_TIERS
    key = [row for row in customers if row.tier in key_tiers]
    no_forecast = [row for row in customers if row.no_forecast]
    return [
        ("strategic-customers-summary", "ai-summary-card", customer_summary_data(strategic)),
        ("key-customers-summary", "ai-summary-card", customer_summary_data(key)),
        ("no-opportunity-summary", "ai-summary-card", customer_summary_data(no_forecast)),
    ]


def growth_customer_facts(
    customers: list[CustomerRow],
    definitions: "WorkbookDefinitions | None",
    viewpoint: str = "总裁视角",
) -> dict:
    if viewpoint == "总裁视角":
        # V1.6 总裁视角 row 7 only counts 战略大客户 and 重要大客户.
        big = [row for row in customers
               if row.tier in STRATEGIC_TIERS or row.tier in ("重要大客户", "重点客户")]
        scope_label = "战略大客户和重要大客户"
    else:
        # V1.6 产品部视角 row 7 counts all four large-customer tiers.
        big = [row for row in customers if big_tier(row.tier)]
        scope_label = "四类大客户"
    no_forecast = [row for row in big if row.no_forecast]
    unsigned = [row for row in big if row.unsigned_exists]
    level = None
    if definitions is not None and (no_forecast or unsigned):
        level = grade_customer_counts(definitions, [len(no_forecast), len(unsigned)])
    tier_counts: dict[str, dict[str, int]] = {}
    for row in big:
        item = tier_counts.setdefault(row.tier, {"no_forecast": 0, "unsigned": 0})
        if row.no_forecast:
            item["no_forecast"] += 1
        if row.unsigned_exists:
            item["unsigned"] += 1
    counts = "、".join(
        f"{tier}无预测 {item['no_forecast']} 家/有商机未签署 {item['unsigned']} 家"
        for tier, item in tier_counts.items()
    )
    risk = (
        f"本年无预测 {len(no_forecast)} 家、有商机未签署 {len(unsigned)} 家（{scope_label}）：{counts}。"
        if big else f"商机客户清单暂无{scope_label}数据。"
    )
    gap_top = sorted(big, key=lambda row: (-_gap(row), row.customer))[:3]
    gap_top = [row for row in gap_top if _gap(row) > 0]
    stage_amounts: dict[str, Decimal] = {}
    for row in big:
        for item in row.opportunities:
            if not item.signed and item.forecast_mwh > 0:
                label = item.stage or "未知阶段"
                stage_amounts[label] = stage_amounts.get(label, Decimal(0)) + item.forecast_mwh
    unsigned_total = sum(stage_amounts.values(), Decimal(0))
    stage_parts = [
        (stage, amount, (amount * 100 / unsigned_total) if unsigned_total else Decimal(0))
        for stage, amount in sorted(stage_amounts.items(), key=lambda pair: (-pair[1], pair[0]))[:2]
    ]
    root_parts = []
    if gap_top:
        root_parts.append(
            "目标差距较大的客户：" + "、".join(
                f"{row.customer}（{_gap(row) / 1000:.2f} GWh）" for row in gap_top
            )
        )
    if stage_parts:
        root_parts.append(
            "未签署商机主要滞留阶段：" + "、".join(
                f"{stage} {amount / 1000:.2f} GWh（占未签商机预测电量 {share:.1f}%）"
                for stage, amount, share in stage_parts
            )
        )
    else:
        root_parts.append("缺少未签署商机的阶段明细，无法定位主要滞留阶段")
    if tier_counts:
        root_parts.append("分客户等级：" + "；".join(
            f"{tier}无预测 {item['no_forecast']} 家、有商机未签署 {item['unsigned']} 家"
            for tier, item in tier_counts.items()
        ))
    hints = reason_hints(definitions, ["F004"]) if definitions is not None else ""
    if hints:
        root_parts.append(f"待核实根因方向：{hints}")
    return {
        "level": level,
        "risk": risk,
        "rootCause": "；".join(root_parts) + "。",
        "no_forecast": len(no_forecast),
        "unsigned": len(unsigned),
        "tier_counts": tier_counts,
        "top_gap_customers": [(row.customer, _gap(row)) for row in gap_top],
        "stage_parts": stage_parts,
    }


def tier_breakdown(customers: list[CustomerRow], tiers: list[str]) -> list[dict]:
    rows = []
    for tier in tiers:
        selected = [row for row in customers if tier_match(row.tier, tier)]
        if not selected:
            continue
        target = sum((row.target_mwh for row in selected), Decimal(0))
        signed = sum((row.signed_forecast_mwh for row in selected), Decimal(0))
        unsigned = sum((row.unsigned_forecast_mwh for row in selected), Decimal(0))
        total = signed + unsigned
        rows.append({
            "tier": tier,
            "count": len(selected),
            "target": target,
            "signed": signed,
            "unsigned": unsigned,
            "forecast": total,
            "gap": target - total,
            "coverage": pct(total, target),
            "no_forecast": sum(1 for row in selected if row.no_forecast),
            "unsigned_exists": sum(1 for row in selected if row.unsigned_exists),
        })
    return rows


def tier_match(customer_tier: str, requested: str) -> bool:
    if customer_tier == requested:
        return True
    if requested == "战略大客户":
        return customer_tier in STRATEGIC_TIERS
    if requested == "重要大客户":
        return customer_tier in ("重要大客户", "重点客户")
    return False
