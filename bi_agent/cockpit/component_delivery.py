"""DEL-01 coordination and DEL-02 revenue confirmation cards."""
from __future__ import annotations

from collections import defaultdict
from datetime import date
from decimal import Decimal

from .component_contract import (
    PLAN_AMOUNT_FIELDS, PLAN_DEVIATION_CARD, SHIPMENT_CONFIRMATION_CARD, SHIPMENT_POWER_FIELD,
)
from .component_evidence import ComponentEvidence
from .component_format import metric
from .component_rules import (
    grade_coordination, grade_plan_deviation, grade_revenue, level_label, revenue_boundaries,
)
from .component_workbooks import WorkbookDefinitions

SCALE = Decimal(100_000_000)


def _slot(code: str, field_type: str) -> dict:
    return {"identifierCode": code, "label": code, "fieldType": field_type}


def _delay_days(as_of: date, planned: date) -> dict:
    days = (as_of - planned).days
    return {"value": days, "formatValue": str(days)}


def _coordination(
    evidence: ComponentEvidence,
    definitions: WorkbookDefinitions,
) -> tuple[list[tuple[str, str, dict, None]], dict]:
    rows = evidence.coordination or []
    if not rows:
        return [], {}
    monthly: dict[str, list[Decimal]] = {}
    customer_gap: dict[str, Decimal] = {}
    customer_sales: dict[str, set[str]] = defaultdict(set)
    department_gap: dict[str, Decimal] = {}
    for row in rows:
        bucket = monthly.setdefault(row.month, [Decimal(0), Decimal(0), Decimal(0)])
        bucket[0] += row.sales_forecast_gwh
        bucket[1] += row.actual_orders_gwh
        bucket[2] += row.capacity_gwh
        gap = row.sales_forecast_gwh - row.actual_orders_gwh
        customer_gap[row.customer] = customer_gap.get(row.customer, Decimal(0)) + gap
        if row.salesperson:
            customer_sales[row.customer].add(row.salesperson)
        cap_gap = row.sales_forecast_gwh - row.capacity_gwh
        department_gap[row.department] = department_gap.get(row.department, Decimal(0)) + cap_gap
    months = sorted(monthly)
    total_forecast = sum((values[0] for values in monthly.values()), Decimal(0))
    total_orders = sum((values[1] for values in monthly.values()), Decimal(0))
    total_capacity = sum((values[2] for values in monthly.values()), Decimal(0))
    order_gap_total = total_forecast - total_orders
    capacity_gap_total = total_forecast - total_capacity
    ratio_orders = abs(order_gap_total) * 100 / total_forecast if total_forecast > 0 else None
    ratio_capacity = abs(capacity_gap_total) * 100 / total_forecast if total_forecast > 0 else None
    ratios = [value for value in (ratio_orders, ratio_capacity) if value is not None]
    max_ratio = max(ratios) if ratios else None
    level = None
    if definitions is not None and "R080" in definitions.rules:
        level = grade_coordination(definitions, max_ratio)
    top_customers = [
        {
            "customer": name, "gap": gap,
            "salesperson": "、".join(sorted(customer_sales.get(name, set()))),
        }
        for name, gap in sorted(customer_gap.items(), key=lambda pair: (-pair[1], pair[0]))
        if gap > 0
    ][:3]
    # Sales attainment per department from targets breakdown (same department dimension).
    attainment: dict[str, dict] = {}
    if evidence.targets:
        for breakdown in evidence.targets.breakdowns:
            if breakdown.dimension != "department":
                continue
            for item in breakdown.rows:
                if item.sales_target_yuan > 0:
                    use_actual = item.sales_actual_yuan is not None
                    numerator = item.sales_actual_yuan if use_actual else item.sales_forecast_yuan
                    if numerator is not None:
                        attainment[item.name] = {
                            "rate": numerator * 100 / item.sales_target_yuan,
                            "basis": "实绩" if use_actual else "预测",
                            "target": item.sales_target_yuan,
                            "value": numerator,
                        }
    department_rows = [
        {
            "department": name, "gap": gap,
            "attainment": attainment.get(name),
        }
        for name, gap in sorted(department_gap.items(), key=lambda pair: (-pair[1], pair[0]))
    ]
    positive_departments = [item for item in department_rows if item["gap"] > 0]
    worst_department = positive_departments[0] if positive_departments else None
    dept_label = "销售部" if evidence.viewpoint == "产品部视角" else "产品部"
    # Monthly pivot rows and summaries.
    plan_rows = []
    capacity_rows = []
    for month in months:
        forecast, orders, capacity = monthly[month]
        label = f"{int(month[-2:])}月"
        plan_rows.append({
            "月份": label,
            "每月销售预测电量": metric(forecast, "GWh", fmt="{:.1f}"),
            "每月实际订单电量": metric(orders, "GWh", fmt="{:.1f}"),
            "差距": metric(forecast - orders, "GWh", fmt="{:.1f}"),
        })
        capacity_rows.append({
            "月份": label,
            "每月销售预测电量": metric(forecast, "GWh", fmt="{:.1f}"),
            "每月产能分配电量": metric(capacity, "GWh", fmt="{:.1f}"),
            "差距": metric(forecast - capacity, "GWh", fmt="{:.1f}"),
        })

    def pivot(rows: list[dict], value_label: str) -> dict:
        return {
            "slots": {
                "columnAxis": [_slot("月份", "Dimension")],
                "rowAxis": [
                    _slot("每月销售预测电量", "Indicator"),
                    _slot(value_label, "Indicator"),
                    _slot("差距", "Indicator"),
                ],
            },
            "rows": rows,
        }

    if order_gap_total >= 0:
        order_sentence = f"本年度累计实际订单电量低于销售预测 **{order_gap_total:.1f} GWh**"
    else:
        order_sentence = f"本年度累计实际订单电量高于销售预测 **{abs(order_gap_total):.1f} GWh**"
    plan_content = order_sentence
    if ratio_orders is not None:
        plan_content += f"，差额占同期累计预测 {ratio_orders:.2f}%（{level_label(level)}）"
    plan_content += "。"
    if top_customers:
        plan_content += "缺口最大的三家客户为 " + "、".join(
            f"**{item['customer']}** 少 {item['gap']:.1f} GWh"
            + (f"（销售代表 {item['salesperson']}）" if item["salesperson"] else "")
            for item in top_customers
        ) + "。"
    else:
        plan_content += "未发现客户侧订单缺口。"
    if capacity_gap_total >= 0:
        cap_sentence = f"本年度累计产能分配低于销售预测 **{capacity_gap_total:.1f} GWh**"
    else:
        cap_sentence = f"本年度累计产能分配高于销售预测 **{abs(capacity_gap_total):.1f} GWh**"
    capacity_content = cap_sentence
    if ratio_capacity is not None:
        capacity_content += f"，差额占同期累计预测 {ratio_capacity:.2f}%（{level_label(level)}）"
    capacity_content += "。"
    if worst_department:
        item = worst_department
        capacity_content += f"**{item['department']}** 受影响最大，累计产能缺口 **{item['gap']:.1f} GWh**"
        if item["attainment"]:
            info = item["attainment"]
            capacity_content += (
                f"；当前销售额达成率（{info['basis']}）**{info['rate']:.1f}%**"
                f"（{info['value'] / SCALE:.1f}／{info['target'] / SCALE:.1f} 亿元）"
            )
        capacity_content += "。"
    else:
        capacity_content += f"各{dept_label}产能分配均不低于销售预测。"
    pubs = [
        (
            "plan-deviation-summary", "ai-summary-card",
            {"title": "AI 分析", "content": plan_content,
             "datasets": {"pivotTable": pivot(plan_rows, "每月实际订单电量")}}, None,
        ),
        (
            "capacity-deviation-summary", "ai-summary-card",
            {"title": "AI 分析", "content": capacity_content,
             "datasets": {"pivotTable": pivot(capacity_rows, "每月产能分配电量")}}, None,
        ),
    ]
    if top_customers:
        forecast_detail = (
            f"缺口最大的客户为 {top_customers[0]['customer']}，少 {top_customers[0]['gap']:.1f} GWh"
            + (f"（销售代表 {top_customers[0]['salesperson']}）"
               if top_customers[0]["salesperson"] else "")
        )
    else:
        forecast_detail = "未发现客户侧订单缺口"
    if order_gap_total >= 0:
        forecast_detail = (
            f"本年度累计实际订单电量比销售预测少 {order_gap_total:.1f} GWh"
            f"（偏差率 {ratio_orders:.2f}%，{level_label(level)}）；" + forecast_detail
        ) if ratio_orders is not None else f"本年度累计实际订单电量比销售预测少 {order_gap_total:.1f} GWh；{forecast_detail}"
    else:
        forecast_detail = (
            f"本年度累计实际订单电量比销售预测多 {abs(order_gap_total):.1f} GWh"
            + (f"（偏差率 {ratio_orders:.2f}%）" if ratio_orders is not None else "")
            + "；" + forecast_detail
        )
    if worst_department:
        cap_detail = (
            f"{worst_department['department']}缺口最大，少 {worst_department['gap']:.1f} GWh"
        )
        if worst_department["attainment"]:
            cap_detail += f"，销售额达成率 {worst_department['attainment']['rate']:.1f}%"
    else:
        cap_detail = f"各{dept_label}产能分配均不低于销售预测"
    item = {
        "id": "coordination",
        "title": "产销协同风险",
        "level": level,
        "levelLabel": level_label(level),
        "confidence": "待评估",
        "metric": f"{order_sentence}；{cap_sentence}",
        "analysis": [
            {"label": "预测偏差", "detail": forecast_detail + "。"},
            {"label": "产能偏差", "detail": cap_detail + "。"},
        ],
    }
    result = {
        "level": level,
        "order_gap_total": order_gap_total,
        "capacity_gap_total": capacity_gap_total,
        "ratio_orders": ratio_orders,
        "ratio_capacity": ratio_capacity,
        "max_ratio": max_ratio,
        "top_customers": top_customers,
        "worst_department": worst_department,
        "department_label": dept_label,
        "item": item,
        "months": months,
        "monthly": monthly,
    }
    return pubs, result


def _delivery_facts(
    evidence: ComponentEvidence,
    definitions: WorkbookDefinitions,
) -> tuple[list[tuple[str, str, dict, None]], dict]:
    delivery = evidence.delivery
    if delivery is None:
        return [], {}
    low, middle, high = revenue_boundaries(definitions)
    overdue = sorted(delivery.unshipped_orders, key=lambda order: (order.planned_date, order.order_id))
    pending = sum((order.pending_yuan for order in overdue), Decimal(0))
    revenue_ratio = pending * 100 / delivery.sales_yuan if delivery.sales_yuan else None
    level = grade_revenue(definitions, revenue_ratio)
    month_amounts = defaultdict(lambda: [Decimal(0), Decimal(0)])
    models = defaultdict(lambda: [Decimal(0), Decimal(0)])
    customers = defaultdict(lambda: [Decimal(0), Decimal(0)])
    for row in delivery.plan:
        difference = row.actual_yuan - row.target_yuan
        index = int(difference > 0)
        amount = abs(difference)
        month_amounts[row.month][index] += amount
        models[row.model][index] += amount
        customers[row.customer][index] += amount
    total_target = sum((row.target_yuan for row in delivery.plan), Decimal(0))
    total_actual = sum((row.actual_yuan for row in delivery.plan), Decimal(0))
    total_delta = total_actual - total_target
    deviation_rate = total_delta * 100 / total_target if total_target else None
    plan_level = grade_plan_deviation(definitions, deviation_rate)
    months_count = len(month_amounts)
    total_reduction = sum((amounts[0] for amounts in month_amounts.values()), Decimal(0))
    total_increase = sum((amounts[1] for amounts in month_amounts.values()), Decimal(0))
    monthly_reduction = total_reduction / months_count if months_count else None
    monthly_increase = total_increase / months_count if months_count else None
    multiple_years = len({month[:4] for month in month_amounts}) > 1
    plan_rows, plan_copy = [], []
    series = PLAN_AMOUNT_FIELDS
    for month, (reduction, increase) in sorted(month_amounts.items()):
        plan_rows.append({
            "月份": month if multiple_years else f"{int(month[-2:])}月",
            series[0]: metric(reduction / SCALE, "亿元", fmt="{:.2f}"),
            series[1]: metric(increase / SCALE, "亿元", fmt="{:.2f}"),
        })
    for index, label in enumerate(series):
        total = sum(amounts[index] for amounts in month_amounts.values()) / SCALE
        rankings = []
        for group_name, group in (("型号", models), ("客户", customers)):
            top = sorted(group.items(), key=lambda pair: (-pair[1][index], pair[0]))[:3]
            if top := [f"{name}（{values[index] / SCALE:.2f} 亿元）" for name, values in top if values[index] > 0]:
                rankings.append(f"{group_name}：{'、'.join(top)}")
        suffix = "，" + "；".join(rankings) if rankings else ""
        plan_copy.append(f"**本年累计{label}：{total:.2f} 亿元**{suffix}。")
    line = {"slots": {
        "categoryAxis": [_slot("月份", "Dimension")],
        "valueAxis": [_slot(label, "Indicator") for label in series],
    }, "rows": plan_rows}
    detail_rows = [{
        "订单编号": order.order_id, "客户": order.customer, "订单名称": order.name,
        "区域": order.region, "产品部": order.department, "应用领域": order.application,
        "产品类型": order.product_type, "电芯型号": order.model,
        SHIPMENT_POWER_FIELD: metric(order.planned_mwh / 1000, "GWh", digits=2),
        "计划出货时间": order.planned_date.isoformat(),
        "滞留天数": _delay_days(evidence.as_of, order.planned_date), "销售代表": order.salesperson,
    } for order in overdue[:10]]
    fields = [
        "订单编号", "客户", "订单名称", "区域", "产品部", "应用领域", "产品类型", "电芯型号",
        SHIPMENT_POWER_FIELD, "计划出货时间", "滞留天数", "销售代表",
    ]
    table_data = {"slots": {"tableFields": [
        _slot(label, "Indicator" if label in (SHIPMENT_POWER_FIELD, "滞留天数") else "Dimension")
        for label in fields
    ]}, "rows": detail_rows}
    grade = (
        f"占同期累计销售额 **{delivery.sales_yuan / SCALE:.2f} 亿元**的 {revenue_ratio:.2f}%，等级 {level_label(level)}。"
        if level else "缺少有效销售额分母，等级待评估。"
    )
    summary = f"未按计划出货 **{len(overdue)} 笔**，影响确认金额 **{pending / SCALE:.2f} 亿元**，{grade}"
    if overdue:
        summary += f"最长滞留 {(evidence.as_of - overdue[0].planned_date).days} 天。"
    if delivery.previous_pending_yuan is not None:
        previous = delivery.previous_pending_yuan
        change = pending - previous
        summary += (
            f"待确认金额较上期{'下降' if change < 0 else '上升' if change > 0 else '持平'}"
            + (f" **{abs(change) / SCALE:.2f} 亿元**" if change != 0 else "")
            + "。"
        )
    if monthly_reduction is not None and monthly_increase is not None:
        summary += (
            f"计划内减量月均 **{monthly_reduction / SCALE:.2f} 亿元**，"
            f"计划外增量月均 **{monthly_increase / SCALE:.2f} 亿元**。"
        )
    plan_extra = []
    if plan_copy:
        plan_extra.extend(plan_copy)
    if deviation_rate is not None:
        if total_delta < 0:
            delta_text = f"低于销售目标 **{abs(total_delta) / SCALE:.2f} 亿元**"
        elif total_delta > 0:
            delta_text = f"高于销售目标 **{total_delta / SCALE:.2f} 亿元**"
        else:
            delta_text = "与销售目标持平（**0.00 亿元**）"
        plan_extra.append(
            f"本年累计出货实绩{delta_text}，"
            f"计划偏差率 {deviation_rate:+.2f}%（{level_label(plan_level)}）"
            + (
                f"；计划内减量月均 {monthly_reduction / SCALE:.2f} 亿元，"
                f"计划外增量月均 {monthly_increase / SCALE:.2f} 亿元。"
                if monthly_reduction is not None and monthly_increase is not None else "。"
            )
        )
    plan_content = "\n\n".join(plan_extra) if plan_extra else ""
    recognition_content = summary
    pubs = [
        (
            SHIPMENT_CONFIRMATION_CARD, "ai-summary-card",
            {"title": "AI 总结", "content": recognition_content, "datasets": {"table": table_data}}, None,
        ),
        (
            PLAN_DEVIATION_CARD, "ai-summary-card",
            {"title": "AI 分析", "content": plan_content, "datasets": {"line": line}}, None,
        ),
    ]
    if overdue:
        longest = overdue[0]
        longest_days = (evidence.as_of - longest.planned_date).days
        ship_detail = (
            f"未按计划出货 {len(overdue)} 个订单，涉及 {pending / SCALE:.2f} 亿元，"
            f"占同期累计销售额 {revenue_ratio:.2f}%（{level_label(level)}）；"
            f"最长滞留 {longest_days} 天（{longest.order_id}，{longest.customer}）。"
        ) if revenue_ratio is not None else (
            f"未按计划出货 {len(overdue)} 个订单，涉及 {pending / SCALE:.2f} 亿元；"
            f"最长滞留 {longest_days} 天（{longest.order_id}，{longest.customer}）；销售额分母缺失，等级待评估。"
        )
    else:
        ship_detail = "本期无未按计划出货订单。"
    if deviation_rate is not None:
        plan_detail = (
            f"本年度累计计划内减量 {total_reduction / SCALE:.2f} 亿元，计划外增量 {total_increase / SCALE:.2f} 亿元"
            + (f"（月均分别为 {monthly_reduction / SCALE:.2f} 亿元、{monthly_increase / SCALE:.2f} 亿元）"
               if monthly_reduction is not None and monthly_increase is not None else "")
            + f"；出货实绩较销售目标偏差率 {deviation_rate:+.2f}%（{level_label(plan_level)}）。"
        )
    else:
        plan_detail = (
            f"本年度累计计划内减量 {total_reduction / SCALE:.2f} 亿元，"
            f"计划外增量 {total_increase / SCALE:.2f} 亿元；销售目标分母缺失，偏差率待评估。"
        )
    item = {
        "id": "recognition",
        "title": "收入确认风险",
        "level": level,
        "levelLabel": level_label(level),
        "confidence": "待评估",
        "metric": f"{pending / SCALE:.2f} 亿元待确认，涉及 {len(overdue)} 笔订单",
        "analysis": [
            {"label": "出货确认分析", "detail": ship_detail},
            {"label": "计划偏差分析", "detail": plan_detail},
        ],
    }
    result = {
        "level": level,
        "revenue_ratio": revenue_ratio,
        "pending_yuan": pending,
        "order_count": len(overdue),
        "longest_days": (evidence.as_of - overdue[0].planned_date).days if overdue else 0,
        "plan_level": plan_level,
        "monthly_reduction": monthly_reduction,
        "monthly_increase": monthly_increase,
        "total_reduction": total_reduction,
        "total_increase": total_increase,
        "deviation_rate": deviation_rate,
        "item": item,
    }
    return pubs, result


def build_delivery(
    evidence: ComponentEvidence,
    definitions: WorkbookDefinitions,
) -> tuple[list[tuple[str, str, dict, None]], dict]:
    publications: list[tuple[str, str, dict, None]] = []
    result: dict = {}
    coordination_pubs, coordination_result = _coordination(evidence, definitions)
    if coordination_result:
        publications.extend(coordination_pubs)
        result["coordination"] = coordination_result
    delivery_pubs, delivery_result = _delivery_facts(evidence, definitions)
    if delivery_result:
        publications.extend(delivery_pubs)
        result["delivery"] = delivery_result
    return publications, result
