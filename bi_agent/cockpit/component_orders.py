"""ORD-01 price / ORD-02 structure cards and order-node analysis items."""
from __future__ import annotations

from decimal import Decimal

from .component_evidence import ComponentEvidence, OrderRow, ShipmentRow, _months
from .component_format import (
    BIG_TIERS, CUSTOMER_GROUP_ORDER, DEPARTMENT_ORDER, PRODUCT_TYPE_ORDER, REGION_ORDER,
    cell, metric, pct, tier_group,
)
from .component_rules import (
    grade_asp_decline, grade_red_zone_share, grade_structure_change, level_label,
)
from .component_workbooks import WorkbookDefinitions

MONEY_PER_WH_BILLION = Decimal(1_000_000_000)  # 1 GWh = 1e9 Wh


def _asp(amount_yuan: Decimal, volume_gwh: Decimal) -> Decimal | None:
    if volume_gwh <= 0:
        return None
    return amount_yuan / (volume_gwh * MONEY_PER_WH_BILLION)


def _month_label(month: str) -> str:
    return f"{int(month[-2:])}月"


def _change(previous: Decimal | None, current: Decimal | None) -> Decimal | None:
    if previous is None or current is None or previous == 0:
        return None
    return (current / previous - 1) * 100


def _decline(previous: Decimal | None, current: Decimal | None) -> Decimal | None:
    if previous is None or current is None or previous == 0:
        return None
    return (previous - current) * 100 / previous


def _source_label(month: str) -> str:
    return "1月" if month.endswith("-01") else f"{_month_label(month)}（首月）"


def _decline_text(value: Decimal | None, digits: int = 1) -> str:
    if value is None:
        return "—"
    return f"降 {value:.{digits}f}%" if value >= 0 else f"升 {abs(value):.{digits}f}%"


def _price_analysis(orders: list[OrderRow], definitions: WorkbookDefinitions) -> dict:
    months = sorted({row.month for row in orders})
    baseline, latest = months[0], months[-1]
    month_totals: dict[str, list[Decimal]] = {}
    model_totals: dict[str, dict[str, list[Decimal]]] = {}
    red_month_totals: dict[str, list[Decimal]] = {}
    red_model_totals: dict[str, list[Decimal]] = {}
    red_customer_totals: dict[str, list[Decimal]] = {}
    red_model_month: dict[str, dict[str, list[Decimal]]] = {}
    red_customer_month: dict[str, dict[str, list[Decimal]]] = {}
    model_volume: dict[str, Decimal] = {}
    red_model_volume: dict[str, Decimal] = {}
    red_model_amount: dict[str, Decimal] = {}
    for row in orders:
        amount = row.amount_yuan
        volume = row.volume_gwh
        bucket = month_totals.setdefault(row.month, [Decimal(0), Decimal(0)])
        bucket[0] += amount
        bucket[1] += volume
        model_month = model_totals.setdefault(row.model, {}).setdefault(row.month, [Decimal(0), Decimal(0)])
        model_month[0] += amount
        model_month[1] += volume
        if row.is_red_zone:
            red_bucket = red_month_totals.setdefault(row.month, [Decimal(0), Decimal(0)])
            red_bucket[0] += amount
            red_bucket[1] += volume
            rm = red_model_totals.setdefault(row.model, [Decimal(0), Decimal(0)])
            rm[0] += amount
            rm[1] += volume
            rc = red_customer_totals.setdefault(row.customer, [Decimal(0), Decimal(0)])
            rc[0] += amount
            rc[1] += volume
            rmm = red_model_month.setdefault(row.model, {}).setdefault(row.month, [Decimal(0), Decimal(0)])
            rmm[0] += amount
            rmm[1] += volume
            rcm = red_customer_month.setdefault(row.customer, {}).setdefault(row.month, [Decimal(0), Decimal(0)])
            rcm[0] += amount
            rcm[1] += volume
        model_volume[row.model] = model_volume.get(row.model, Decimal(0)) + volume
        if row.is_red_zone:
            red_model_volume[row.model] = red_model_volume.get(row.model, Decimal(0)) + volume
            red_model_amount[row.model] = red_model_amount.get(row.model, Decimal(0)) + amount
    monthly_asp = {
        month: _asp(bucket[0], bucket[1]) for month, bucket in month_totals.items()
    }
    base_asp, last_asp = monthly_asp.get(baseline), monthly_asp.get(latest)
    product_decline = _decline(base_asp, last_asp)
    product_level = grade_asp_decline(definitions, product_decline)
    model_declines = []
    for model, by_month in model_totals.items():
        base = by_month.get(baseline)
        last = by_month.get(latest)
        if not base or not last:
            continue
        base_price, last_price = _asp(base[0], base[1]), _asp(last[0], last[1])
        decline = _decline(base_price, last_price)
        if decline is None:
            continue
        model_declines.append({
            "model": model, "base": base_price, "latest": last_price, "decline": decline,
        })
    model_declines.sort(key=lambda item: (-item["decline"], item["model"]))
    red_monthly = {
        month: {
            "asp": _asp(bucket[0], bucket[1]),
            "share": pct(bucket[1], month_totals.get(month, [Decimal(0), Decimal(0)])[1]),
            "volume": bucket[1],
            "amount": bucket[0],
        }
        for month, bucket in red_month_totals.items()
    }
    red_base = red_monthly.get(baseline, {}).get("asp")
    red_last = red_monthly.get(latest, {}).get("asp")
    red_decline = _decline(red_base, red_last)
    red_level = grade_asp_decline(definitions, red_decline)
    latest_red_share = red_monthly.get(latest, {}).get("share")
    red_share_level = grade_red_zone_share(definitions, latest_red_share)
    max_red_month = max(red_monthly.items(), key=lambda pair: (pair[1]["share"] or Decimal(0), pair[0]), default=None)
    model_red_share = {
        model: pct(volume, model_volume.get(model)) for model, volume in red_model_volume.items()
    }
    top_red_model = max(model_red_share.items(), key=lambda pair: (pair[1] or Decimal(0), pair[0]), default=None)
    top_red_customer = max(
        red_customer_totals.items(), key=lambda pair: (pair[1][1], pair[0]), default=None,
    )
    red_model_declines = []
    for model, by_month in red_model_month.items():
        base = by_month.get(baseline)
        last = by_month.get(latest)
        if not base or not last:
            continue
        decline = _decline(_asp(base[0], base[1]), _asp(last[0], last[1]))
        if decline is not None:
            red_model_declines.append({
                "model": model, "decline": decline,
                "base": _asp(base[0], base[1]), "latest": _asp(last[0], last[1]),
            })
    red_model_declines.sort(key=lambda item: (-item["decline"], item["model"]))
    red_customer_declines = []
    for customer, by_month in red_customer_month.items():
        base = by_month.get(baseline)
        last = by_month.get(latest)
        if not base or not last:
            continue
        decline = _decline(_asp(base[0], base[1]), _asp(last[0], last[1]))
        if decline is not None:
            red_customer_declines.append({
                "customer": customer, "decline": decline,
                "base": _asp(base[0], base[1]), "latest": _asp(last[0], last[1]),
            })
    red_customer_declines.sort(key=lambda item: (-item["decline"], item["customer"]))

    # Big-customer quantity/price scissors (strategic/core/key/product-line).
    big_rows = [row for row in orders if row.customer_tier in BIG_TIERS]
    big_month: dict[str, list[Decimal]] = {}
    big_customer_month: dict[str, dict[str, list[Decimal]]] = {}
    for row in big_rows:
        bucket = big_month.setdefault(row.month, [Decimal(0), Decimal(0)])
        bucket[0] += row.amount_yuan
        bucket[1] += row.volume_gwh
        cm = big_customer_month.setdefault(row.customer, {}).setdefault(
            row.month, [Decimal(0), Decimal(0)],
        )
        cm[0] += row.amount_yuan
        cm[1] += row.volume_gwh
    big_base = big_month.get(baseline)
    big_last = big_month.get(latest)
    big_base_asp = _asp(*big_base) if big_base else None
    big_last_asp = _asp(*big_last) if big_last else None
    big_decline = _decline(big_base_asp, big_last_asp)
    big_sales_growth = _change(big_base[0] if big_base else None, big_last[0] if big_last else None)
    big_level = grade_asp_decline(definitions, big_decline)
    customer_rows = []
    for customer, by_month in big_customer_month.items():
        base = by_month.get(baseline)
        last = by_month.get(latest)
        if not base or not last:
            continue
        base_price, last_price = _asp(base[0], base[1]), _asp(last[0], last[1])
        decline = _decline(base_price, last_price)
        growth = _change(base[0], last[0])
        if decline is None or growth is None:
            continue
        customer_rows.append({
            "customer": customer, "base_amount": base[0], "latest_amount": last[0],
            "sales_growth": growth, "base_asp": base_price, "latest_asp": last_price,
            "decline": decline, "scissors": growth + decline,
        })
    customer_rows.sort(key=lambda item: (-item["scissors"], item["customer"]))
    top_scissors = customer_rows[0] if customer_rows else None
    top_decline_customer = max(
        customer_rows, key=lambda item: (item["decline"], item["customer"]), default=None,
    )
    big_rows_monthly = []
    for month in months:
        bucket = big_month.get(month)
        if not bucket:
            continue
        amount, volume = bucket
        growth = _change(big_base[0] if big_base else None, amount)
        big_rows_monthly.append({
            "month": month, "amount": amount, "volume": volume,
            "asp": _asp(amount, volume), "growth": growth,
        })
    levels = [level for level in (product_level, red_level, big_level, red_share_level) if level is not None]
    overall_level = max(levels) if levels else None
    return {
        "months": months,
        "baseline": baseline, "latest": latest,
        "monthly_asp": monthly_asp,
        "base_asp": base_asp, "last_asp": last_asp,
        "product_decline": product_decline, "product_level": product_level,
        "model_declines": model_declines,
        "red_monthly": red_monthly, "red_base_asp": red_base, "red_last_asp": red_last,
        "red_decline": red_decline, "red_level": red_level,
        "latest_red_share": latest_red_share, "red_share_level": red_share_level,
        "max_red_month": max_red_month, "top_red_model": top_red_model,
        "top_red_customer": top_red_customer,
        "red_model_declines": red_model_declines,
        "red_customer_declines": red_customer_declines,
        "big_base": big_base, "big_last": big_last,
        "big_base_asp": big_base_asp, "big_last_asp": big_last_asp,
        "big_decline": big_decline, "big_sales_growth": big_sales_growth,
        "big_level": big_level, "customer_rows": customer_rows,
        "top_scissors": top_scissors, "top_decline_customer": top_decline_customer,
        "big_monthly": big_rows_monthly,
        "overall_level": overall_level,
    }


def _price_metric_text(analysis: dict) -> str:
    base_label = _source_label(analysis["baseline"])
    parts = []
    if analysis["product_decline"] is not None:
        parts.append(f"产品平均售价较{base_label}降幅 {analysis['product_decline']:.1f}%")
    if analysis["red_decline"] is not None:
        if analysis["red_decline"] >= 0:
            parts.append(f"红区订单均价降幅 {analysis['red_decline']:.1f}%")
        else:
            parts.append(f"红区订单均价升幅 {abs(analysis['red_decline']):.1f}%")
    if analysis["latest_red_share"] is not None:
        parts.append(f"红区电量占比 {analysis['latest_red_share']:.1f}%")
    if analysis["big_decline"] is not None:
        if analysis["big_decline"] >= 0:
            parts.append(f"大客户均价降幅 {analysis['big_decline']:.1f}%")
        else:
            parts.append(f"大客户均价升幅 {abs(analysis['big_decline']):.1f}%")
    if analysis["big_sales_growth"] is not None:
        parts.append(
            f"大客户销售额较{base_label}{'增长' if analysis['big_sales_growth'] >= 0 else '下降'} "
            f"{abs(analysis['big_sales_growth']):.1f}%"
        )
    return "；".join(parts) + "。" if parts else "暂无订单价格证据。"


def _price_item(analysis: dict) -> dict:
    base_label = _source_label(analysis["baseline"])
    product_detail_parts = []
    if analysis["product_decline"] is not None:
        product_detail_parts.append(
            f"{_month_label(analysis['baseline'])}至{_month_label(analysis['latest'])}产品平均售价由 "
            f"{analysis['base_asp']:.3f} 降至 {analysis['last_asp']:.3f} 元／Wh，累计降幅 "
            f"{analysis['product_decline']:.1f}%（{level_label(analysis['product_level'])}）"
        )
    if analysis["model_declines"]:
        top = analysis["model_declines"][:3]
        product_detail_parts.append("降幅居前：" + "、".join(
            f"{item['model']} 降 {item['decline']:.1f}%" if item["decline"] >= 0
            else f"{item['model']} 升 {abs(item['decline']):.1f}%"
            for item in top
        ))
    red_parts = []
    if analysis["red_decline"] is not None:
        if analysis["red_decline"] >= 0:
            red_parts.append(f"红区订单均价降幅 {analysis['red_decline']:.1f}%")
        else:
            red_parts.append(f"红区订单均价升幅 {abs(analysis['red_decline']):.1f}%")
    if analysis["latest_red_share"] is not None:
        red_parts.append(
            f"红区电量占比 {analysis['latest_red_share']:.1f}%（{level_label(analysis['red_share_level'])}）"
        )
    if analysis["max_red_month"]:
        month, values = analysis["max_red_month"]
        if values["share"] is not None:
            red_parts.append(f"红区占比最高月份 {_month_label(month)}（{values['share']:.1f}%）")
    if analysis["top_red_model"]:
        model, share = analysis["top_red_model"]
        if share is not None:
            red_parts.append(f"红区占比最高型号 {model}（{share:.1f}%）")
    if analysis["top_red_customer"]:
        customer, values = analysis["top_red_customer"]
        red_parts.append(f"主要让价客户 {customer}（红区 {values[1]:.2f} GWh）")
    big_parts = []
    if analysis["big_sales_growth"] is not None and analysis["big_decline"] is not None:
        big_parts.append(
            f"战略与重点客户样本销售额较{base_label}增长 {analysis['big_sales_growth']:.1f}%，"
            f"加权均价{_decline_text(analysis['big_decline'])}"
        )
    if analysis["top_scissors"]:
        item = analysis["top_scissors"]
        big_parts.append(
            f"量价剪刀差最大：{item['customer']}（销售额 {item['sales_growth']:+.1f}%，"
            f"均价{_decline_text(item['decline'])}）"
        )
    if analysis["top_decline_customer"]:
        item = analysis["top_decline_customer"]
        big_parts.append(
            f"均价降幅最大：{item['customer']}（均价{_decline_text(item['decline'])}，"
            f"销售额 {item['sales_growth']:+.1f}%）"
        )
    analysis_items = [
        {"label": "产品售价", "detail": "；".join(product_detail_parts) + "。" if product_detail_parts else "暂无订单价格证据。"},
        {"label": "红区订单", "detail": "；".join(red_parts) + "。" if red_parts else "本期无红区订单证据。"},
        {"label": "大客户量价", "detail": "；".join(big_parts) + "。" if big_parts else "暂无四大客户成交样本。"},
    ]
    return {
        "id": "price",
        "title": "价格恶化风险",
        "level": analysis["overall_level"],
        "levelLabel": level_label(analysis["overall_level"]),
        "confidence": "待评估",
        "metric": _price_metric_text(analysis),
        "analysis": analysis_items,
    }


def _price_publications(analysis: dict) -> list[tuple[str, str, dict, None]]:
    pubs: list[tuple[str, str, dict, None]] = []
    base = analysis["baseline"]
    latest = analysis["latest"]
    base_label = _source_label(base)
    base_month = _month_label(base)
    latest_month = _month_label(latest)
    # average-price-trend
    content_parts = []
    if analysis["base_asp"] is not None and analysis["last_asp"] is not None:
        direction = f"降 {analysis['product_decline']:.1f}%" if (analysis["product_decline"] or 0) >= 0 else f"升 {abs(analysis['product_decline']):.1f}%"
        content_parts.append(
            f"{base_month}至{latest_month}产品平均售价由 {analysis['base_asp']:.3f} 元／Wh 变为 "
            f"{analysis['last_asp']:.3f} 元／Wh，累计{direction}。"
        )
    else:
        content_parts.append("产品平均售价缺少基期或本期有效数据。")
    if analysis["model_declines"]:
        lines = []
        for item in analysis["model_declines"][:3]:
            delta = item["base"] - item["latest"]
            lines.append(
                f"**{item['model']} 降 {item['decline']:.1f}%**，平均售价由 {item['base']:.3f} 降至 "
                f"{item['latest']:.3f} 元／Wh，减少 {delta:.3f} 元／Wh。"
                if item["decline"] >= 0 else
                f"**{item['model']} 升 {abs(item['decline']):.1f}%**，平均售价由 {item['base']:.3f} 升至 "
                f"{item['latest']:.3f} 元／Wh。"
            )
        content_parts.append(
            f"按 {latest_month}相对 {base_label} 的降幅比较，以下三个型号降幅最大。\n" + "\n".join(lines)
        )
    line_rows = [
        {
            "month": _month_label(month),
            "price": metric(analysis["monthly_asp"].get(month), "元／Wh", fmt="{:.3f}"),
        }
        for month in analysis["months"]
    ]
    line = {
        "slots": {
            "categoryAxis": [{"identifierCode": "month", "label": "月份", "fieldType": "Dimension"}],
            "valueAxis": [{"identifierCode": "price", "label": "产品平均售价", "fieldType": "Indicator"}],
        },
        "rows": line_rows,
    }
    pubs.append((
        "average-price-trend", "ai-summary-card",
        {"title": "AI 分析", "content": "\n".join(content_parts), "datasets": {"line": line}}, None,
    ))
    # red-zone-average-price-trend
    red_parts = []
    if analysis["red_base_asp"] is not None and analysis["red_last_asp"] is not None:
        decline_text = (
            f"降幅 {analysis['red_decline']:.1f}%" if (analysis["red_decline"] or 0) >= 0
            else f"升幅 {abs(analysis['red_decline']):.1f}%"
        )
        red_parts.append(
            f"红区订单产品平均售价由 {base_month} {analysis['red_base_asp']:.3f} 变为 "
            f"{latest_month} {analysis['red_last_asp']:.3f} 元／Wh，{decline_text}"
        )
    else:
        red_parts.append("红区订单平均售价缺少基期或本期有效数据")
    if analysis["latest_red_share"] is not None:
        red_parts.append(
            f"{latest_month}红区订单电量占比 {analysis['latest_red_share']:.1f}%"
            f"（{level_label(analysis['red_share_level'])}）"
        )
    if analysis["red_model_declines"]:
        red_parts.append("分型号红区均价降幅居前：" + "、".join(
            f"{item['model']} {item['decline']:.1f}%" for item in analysis["red_model_declines"][:3]
        ))
    if analysis["red_customer_declines"]:
        red_parts.append("分客户红区均价降幅居前：" + "、".join(
            f"{item['customer']} {item['decline']:.1f}%" for item in analysis["red_customer_declines"][:3]
        ))
    if analysis["max_red_month"]:
        month, values = analysis["max_red_month"]
        red_parts.append(
            f"红区电量占比最高的月份为 {_month_label(month)}（{values['share']:.1f}%）"
        )
    if analysis["top_red_model"]:
        model, share = analysis["top_red_model"]
        red_parts.append(f"红区占比最高的型号为 {model}（{share:.1f}%）")
    if analysis["top_red_customer"]:
        customer, values = analysis["top_red_customer"]
        red_parts.append(f"主要让价客户为 {customer}（红区电量 {values[1]:.2f} GWh）")
    red_line_rows = [
        {
            "month": _month_label(month),
            "price": metric(
                analysis["red_monthly"].get(month, {}).get("asp"), "元／Wh", fmt="{:.3f}",
            ),
        }
        for month in analysis["months"]
    ]
    red_line = {
        "slots": {
            "categoryAxis": [{"identifierCode": "month", "label": "月份", "fieldType": "Dimension"}],
            "valueAxis": [{"identifierCode": "price", "label": "红区订单产品平均售价", "fieldType": "Indicator"}],
        },
        "rows": red_line_rows,
    }
    pubs.append((
        "red-zone-average-price-trend", "ai-summary-card",
        {"title": "AI 分析", "content": "；".join(red_parts) + "。", "datasets": {"line": red_line}}, None,
    ))
    # key-customer-sales-price-trend
    big_parts = []
    if (
        analysis["big_base"] and analysis["big_last"]
        and analysis["big_sales_growth"] is not None
        and analysis["big_decline"] is not None
        and analysis["big_base_asp"] is not None
        and analysis["big_last_asp"] is not None
    ):
        big_parts.append(
            f"战略与重点客户样本的月销售额由 {analysis['big_base'][0] / 10_000:,.0f} 增至 "
            f"{analysis['big_last'][0] / 10_000:,.0f} 万元，较{base_label}增长 "
            f"**{analysis['big_sales_growth']:.1f}%**。同期平均售价由 {analysis['big_base_asp']:.3f} 降至 "
            f"{analysis['big_last_asp']:.3f} 元／Wh，均价{_decline_text(analysis['big_decline'])}。"
        )
    else:
        big_parts.append(
            "战略与重点客户样本缺少基期或本期成交数据，销售额增幅与均价降幅待评估。"
        )
    if analysis["top_scissors"]:
        item = analysis["top_scissors"]
        big_parts.append(
            f"**{item['customer']} 量价剪刀差最大**，销售额较{base_label} {item['sales_growth']:+.1f}%，"
            f"均价{_decline_text(item['decline'])}。"
        )
    if analysis["top_decline_customer"]:
        item = analysis["top_decline_customer"]
        big_parts.append(
            f"均价降幅最大的客户为 **{item['customer']}**（均价{_decline_text(item['decline'])}），"
            f"同期销售额由 {item['base_amount'] / 10_000:,.0f} 变为 "
            f"{item['latest_amount'] / 10_000:,.0f} 万元（{item['sales_growth']:+.1f}%）。"
        )
    dual_rows = [
        {
            "month": _month_label(item["month"]),
            "growth": metric(item["growth"], "%", digits=1),
            "price": metric(item["asp"], "元／Wh", fmt="{:.3f}"),
        }
        for item in analysis["big_monthly"]
    ]
    dual = {
        "slots": {
            "categoryAxis": [{"identifierCode": "month", "label": "月份", "fieldType": "Dimension"}],
            "leftAxis": [{
                "identifierCode": "growth", "label": "销售额较 1 月增长",
                "fieldType": "Indicator", "seriesType": "line",
            }],
            "rightAxis": [{
                "identifierCode": "price", "label": "平均售价",
                "fieldType": "Indicator", "seriesType": "line",
            }],
        },
        "rows": dual_rows,
    }
    pubs.append((
        "key-customer-sales-price-trend", "ai-summary-card",
        {"title": "AI 分析", "content": "\n".join(big_parts), "datasets": {"dual-line": dual}}, None,
    ))
    return pubs


# ---------------------------------------------------------------------------
# Structure


def _structure_dimensions(viewpoint: str) -> list[tuple[str, str, tuple[str, ...]]]:
    if viewpoint == "产品部视角":
        return [
            ("product", "product-mix-summary", PRODUCT_TYPE_ORDER),
            ("customer", "customer-mix-summary", CUSTOMER_GROUP_ORDER),
            ("department", "regional-sales-mix-summary", DEPARTMENT_ORDER),
        ]
    return [
        ("product", "product-mix-summary", PRODUCT_TYPE_ORDER),
        ("customer", "customer-mix-summary", CUSTOMER_GROUP_ORDER),
        ("region", "regional-sales-mix-summary", REGION_ORDER),
    ]


def _structure_analysis(
    evidence: ComponentEvidence,
    shipments: list[ShipmentRow],
    definitions: WorkbookDefinitions,
) -> dict:
    begin, cutoff = evidence.period[0], evidence.cutoff
    if begin.year != cutoff.year:
        raise ValueError("发货结构须为单一年度查询")
    expected_months = sorted(_months(begin, cutoff))
    dimensions = _structure_dimensions(evidence.viewpoint)
    # Raw categories per dimension.
    def category_for(dimension: str, row: ShipmentRow) -> str:
        if dimension == "product":
            return "PACK" if row.product_type == "系统" else row.product_type
        if dimension == "customer":
            return tier_group(row.customer_tier)
        if dimension == "region":
            return row.region
        return row.department

    results: dict[str, dict] = {}
    for dimension, card_id, base_series in dimensions:
        categories = list(base_series)
        extra = sorted({
            category_for(dimension, row) for row in shipments
        } - set(categories))
        categories.extend(extra)
        cumulative: dict[str, Decimal] = {category: Decimal(0) for category in categories}
        monthly_rows = []
        first_shares: dict[str, Decimal] | None = None
        last_shares: dict[str, Decimal] = {category: Decimal(0) for category in categories}
        pack_history: list[Decimal | None] = []
        for month in expected_months:
            for row in shipments:
                if row.month == month:
                    cumulative[category_for(dimension, row)] += row.volume_gwh
            total = sum(cumulative.values(), Decimal(0))
            shares = {
                category: (cumulative[category] * 100 / total) if total else Decimal(0)
                for category in categories
            }
            if first_shares is None:
                first_shares = dict(shares)
            last_shares = shares
            if dimension == "product":
                pack_history.append(shares.get("PACK"))
            monthly_rows.append({
                "月份": f"截至{int(month[-2:])}月",
                **{category: cell(shares[category], "%", digits=1) for category in categories},
            })
        changes = {
            category: last_shares[category] - (first_shares or {}).get(category, Decimal(0))
            for category in categories
        }
        most_changed = max(
            categories, key=lambda category: (abs(changes[category]), category),
        ) if categories else None
        max_abs_change = abs(changes[most_changed]) if most_changed else None
        level = None
        if definitions is not None and "R085" in definitions.rules and max_abs_change is not None:
            level = grade_structure_change(definitions, max_abs_change)
        monthly_series = {
            "slots": {
                "categoryAxis": [{"identifierCode": "月份", "label": "月份", "fieldType": "Dimension"}],
                "valueAxis": [
                    {"identifierCode": category, "label": category, "fieldType": "Indicator", "stack": "stack"}
                    for category in categories
                ],
            },
            "rows": monthly_rows,
        }
        results[dimension] = {
            "dimension": dimension,
            "card_id": card_id,
            "series": categories,
            "rows": monthly_rows,
            "first_shares": first_shares or {},
            "last_shares": last_shares,
            "changes": changes,
            "most_changed": most_changed,
            "max_abs_change": max_abs_change,
            "level": level,
            "dataset": monthly_series,
            "pack_history": pack_history,
            "first_month": expected_months[0],
            "last_month": expected_months[-1],
        }
    # Raw-tier shares for customer subject threshold and viewpoints.
    raw_tier_totals: dict[str, Decimal] = {}
    total_shipments = sum((row.volume_gwh for row in shipments), Decimal(0))
    if total_shipments:
        for row in shipments:
            raw_tier_totals[row.customer_tier] = raw_tier_totals.get(row.customer_tier, Decimal(0)) + row.volume_gwh
    levels = [item["level"] for item in results.values() if item["level"] is not None]
    return {
        "dimensions": results,
        "raw_tier_shares": {
            tier: volume * 100 / total_shipments for tier, volume in raw_tier_totals.items()
        } if total_shipments else {},
        "overall_level": max(levels) if levels else None,
        "first_month": expected_months[0],
        "last_month": expected_months[-1],
    }


def _product_mix_content(item: dict) -> str:
    latest = int(item["last_month"][-2:])
    first = item["first_shares"]
    last = item["last_shares"]
    changes = item["changes"]
    history = item["pack_history"]
    pack_trend = "—"
    if len(history) >= 2:
        if all(history[i] <= history[i - 1] for i in range(1, len(history))) and history[-1] < history[0]:
            pack_trend = "逐月下降"
        elif history[-1] < history[0]:
            pack_trend = "总体下降"
        elif history[-1] > history[0]:
            pack_trend = "上升"
        else:
            pack_trend = "基本持平"
    cell_share = float(last.get("电芯", Decimal(0)))
    pack_first = float(first.get("PACK", Decimal(0)))
    pack_last = float(last.get("PACK", Decimal(0)))
    other = float(last.get("其他", Decimal(0)))
    text = (
        f"截至{latest}月，电芯累计发货占比 **{cell_share:.1f}%**"
        f"（建议值：≤80%，{'偏高' if cell_share > 80 else '未超过建议值'}）。"
    )
    text += (
        f"PACK 累计占比{pack_trend}，由 {pack_first:.1f}% 变为 **{pack_last:.1f}%**"
        f"（{changes.get('PACK', Decimal(0)):+.1f} 个百分点）；其他占比 **{other:.1f}%**。"
    )
    if cell_share > 80 and pack_last < pack_first:
        text += "出货结构进一步向电芯集中。"
    return text


def _customer_mix_content(item: dict, viewpoint: str, raw_tier_shares: dict) -> str:
    latest = int(item["last_month"][-2:])
    first = item["first_shares"]
    last = item["last_shares"]
    changes = item["changes"]
    subject = "重点客户" if viewpoint == "产品部视角" else "战略客户"
    raw_subject = "重要大客户" if viewpoint == "产品部视角" else "战略大客户"
    subject_share = raw_tier_shares.get(raw_subject)
    if subject_share is None:
        subject_share = last.get(subject)
    subject_first = first.get(subject, Decimal(0))
    subject_last = last.get(subject, Decimal(0))
    most = item["most_changed"]
    most_change = changes.get(most, Decimal(0)) if most else Decimal(0)
    if viewpoint == "产品部视角" and subject_share is not None:
        text = (
            f"截至{latest}月，按原始客户分级口径，{raw_subject}累计发货占比 **{subject_share:.1f}%**"
            f"（建议值：≤40%）；合同序列“重点客户”累计占比由 {subject_first:.1f}% 变为 "
            f"**{subject_last:.1f}%**（变化 {subject_last - subject_first:+.1f} 个百分点）。"
        )
    else:
        text = (
            f"截至{latest}月，{subject}累计发货占比由 {subject_first:.1f}% 变为 **{subject_last:.1f}%**"
            f"（变化 {subject_last - subject_first:+.1f} 个百分点"
            + ("，建议值：≤40%" if subject_share is not None else "")
            + f"）。"
        )
        if subject_share is not None:
            text += f"按原始客户分级口径，{raw_subject}累计占比 **{subject_share:.1f}%**。"
    if most:
        text += (
            f"变化最明显的分级为 **{most}**（{most_change:+.1f} 个百分点）。"
        )
    top_first = max(first.values()) if first else Decimal(0)
    top_last = max(last.values()) if last else Decimal(0)
    text += (
        f"客户集中度（最高分级占比）由 {top_first:.1f}% 变为 {top_last:.1f}%，"
        f"{'上升' if top_last > top_first else '下降' if top_last < top_first else '基本稳定'}。"
    )
    return text


def _regional_mix_content(item: dict, viewpoint: str) -> str:
    latest = int(item["last_month"][-2:])
    first = item["first_shares"]
    last = item["last_shares"]
    changes = item["changes"]
    series = item["series"]
    parts = []
    for category in series:
        parts.append(
            f"{category}累计占比 **{last[category]:.1f}%**（由 {first[category]:.1f}% 变化 "
            f"{changes[category]:+.1f} 个百分点）"
        )
    text = f"截至{latest}月，" + "；".join(parts) + "。"
    most = item["most_changed"]
    if most:
        direction = "上升" if changes[most] >= 0 else "下降"
        if viewpoint == "总裁视角" and most in ("国内", "海外"):
            if most == "海外" and changes[most] < 0:
                text += f"海外占比{direction}，出货进一步向国内集中。"
            elif most == "海外" and changes[most] > 0:
                text += f"海外占比{direction}，出货向海外倾斜。"
            else:
                text += f"{most}占比{direction} {abs(changes[most]):.1f} 个百分点。"
        else:
            text += f"{most}占比变化最明显（{direction} {abs(changes[most]):.1f} 个百分点），出货向该主体集中。"
    return text


def _structure_metric(item: dict, viewpoint: str) -> str:
    product = item["dimensions"].get("product")
    customer = item["dimensions"].get("customer")
    org_key = "department" if viewpoint == "产品部视角" else "region"
    org = item["dimensions"].get(org_key)
    parts = []
    if product:
        last = product["last_shares"]
        parts.append(
            f"电芯占比 {last.get('电芯', Decimal(0)):.1f}%（{'偏高' if last.get('电芯', Decimal(0)) > 80 else '未超建议值'}），"
            f"PACK 占比 {last.get('PACK', Decimal(0)):.1f}%"
        )
    if customer:
        last = customer["last_shares"]
        parts.append("、".join(f"{name}占比 {value:.1f}%" for name, value in last.items()))
    if org:
        last = org["last_shares"]
        label = "销售部" if viewpoint == "产品部视角" else "区域"
        parts.append(f"{label}：" + "、".join(f"{name} {value:.1f}%" for name, value in last.items()))
    return "本年累计发货中，" + "；".join(parts) + "。" if parts else "暂无发货结构证据。"


def _structure_item(analysis: dict, viewpoint: str) -> dict:
    items = analysis["dimensions"]
    product = items.get("product")
    customer = items.get("customer")
    org_key = "department" if viewpoint == "产品部视角" else "region"
    org = items.get(org_key)
    analysis_items = []
    if product:
        analysis_items.append({"label": "产品结构变化", "detail": _product_mix_content(product)})
    if customer:
        analysis_items.append({
            "label": "客户结构变化",
            "detail": _customer_mix_content(customer, viewpoint, analysis["raw_tier_shares"]),
        })
    if org:
        label = "销售部结构变化" if viewpoint == "产品部视角" else "区域结构变化"
        analysis_items.append({"label": label, "detail": _regional_mix_content(org, viewpoint)})
    return {
        "id": "structure",
        "title": "结构变化风险",
        "level": analysis["overall_level"],
        "levelLabel": level_label(analysis["overall_level"]),
        "confidence": "待评估",
        "metric": _structure_metric(analysis, viewpoint),
        "analysis": analysis_items,
    }


def build_orders(
    evidence: ComponentEvidence,
    definitions: WorkbookDefinitions,
) -> tuple[list[tuple[str, str, dict, None]], dict]:
    publications: list[tuple[str, str, dict, None]] = []
    result: dict = {}
    if evidence.orders:
        price_analysis = _price_analysis(evidence.orders, definitions)
        publications.extend(_price_publications(price_analysis))
        result["price"] = price_analysis
        result["price_item"] = _price_item(price_analysis)
    if evidence.shipments:
        structure_analysis = _structure_analysis(evidence, evidence.shipments, definitions)
        dims = structure_analysis["dimensions"]
        product = dims.get("product")
        customer = dims.get("customer")
        if customer:
            customer_text = _customer_mix_content(
                customer, evidence.viewpoint, structure_analysis["raw_tier_shares"],
            )
            level_text = level_label(customer["level"])
            content = customer_text + (f"结构变化等级：**{level_text}**。" if customer["level"] is not None else "")
            publications.append((
                "customer-mix-summary", "ai-summary-card",
                {"title": "AI 分析", "content": content,
                 "datasets": {"stacked-bar": customer["dataset"]}}, None,
            ))
        if product:
            product_text = _product_mix_content(product)
            level_text = level_label(product["level"])
            content = product_text + (f"结构变化等级：**{level_text}**。" if product["level"] is not None else "")
            publications.append((
                "product-mix-summary", "ai-summary-card",
                {"title": "AI 分析", "content": content,
                 "datasets": {"stacked-bar": product["dataset"]}}, None,
            ))
        org_key = "department" if evidence.viewpoint == "产品部视角" else "region"
        org = dims.get(org_key)
        if org:
            content = _regional_mix_content(org, evidence.viewpoint)
            if org["level"] is not None:
                content += f"结构变化等级：**{level_label(org['level'])}**。"
            publications.append((
                "regional-sales-mix-summary", "ai-summary-card",
                {"title": "AI 分析", "content": content,
                 "datasets": {"stacked-bar": org["dataset"]}}, None,
            ))
        result["structure"] = structure_analysis
        result["structure_item"] = _structure_item(structure_analysis, evidence.viewpoint)
    return publications, result
