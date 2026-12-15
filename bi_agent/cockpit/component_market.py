"""Build market analysis datasets and summaries from scoped business evidence."""
from __future__ import annotations

from decimal import Decimal
from typing import TYPE_CHECKING

from .component_contract import MARKET_DATASETS, MARKET_FORECAST_CARD, MARKET_PRODUCTS, MARKET_SHARE_CARD, MARKET_UNITS
from .component_evidence import MarketForecastYear, MarketShipmentMonth
from .component_rules import grade_global_market, grade_market_share, grade_region_market_growth, level_label

if TYPE_CHECKING:
    from .component_workbooks import WorkbookDefinitions


def _dataset(card: str, name: str, rows: list[dict]) -> dict:
    slots = {
        axis: [
            {"identifierCode": field, "label": field,
             "fieldType": "Indicator" if field in MARKET_UNITS else "Dimension"}
            for field in fields
        ]
        for axis, fields in MARKET_DATASETS[card][name].items()
    }
    if name == "grouped-bar":
        slots["group"][0]["groupDisplay"] = "stack"
    return {"slots": slots, "rows": rows}


def _metric(value: Decimal, field: str) -> dict:
    return {"value": float(value), "unit": MARKET_UNITS[field], "formatValue": f"{value:.2f}"}


def _pct(value: Decimal, digits: int = 1) -> str:
    return f"{value:.{digits}f}%"


def analyze_market_forecast(
    years: list[MarketForecastYear],
    definitions: "WorkbookDefinitions | None" = None,
) -> dict:
    years = sorted(years, key=lambda item: item.year)
    totals = {item.year: sum(item.by_product_gwh.values()) for item in years}
    ordered_years = [item.year for item in years]
    yearly_growth: dict[int, Decimal] = {}
    for previous, current in zip(ordered_years, ordered_years[1:]):
        if totals[previous]:
            yearly_growth[current] = (totals[current] / totals[previous] - 1) * 100
    latest_year = ordered_years[-1]
    previous_year = ordered_years[-2] if len(ordered_years) > 1 else None
    global_growth = yearly_growth.get(latest_year)
    previous_growth = yearly_growth.get(previous_year) if previous_year is not None else None
    slowdown = (previous_growth - global_growth) if (previous_growth is not None and global_growth is not None) else None
    regions = sorted(
        years[0].by_region_gwh,
        key=lambda region: (-years[0].by_region_gwh[region], region),
    )
    region_rows: list[dict] = []
    for region in regions:
        latest_value = years[-1].by_region_gwh[region]
        previous_value = years[-2].by_region_gwh[region] if len(years) > 1 else None
        growth = ((latest_value / previous_value - 1) * 100) if (previous_value and previous_value > 0) else None
        level, diff = (None, None)
        if (
            definitions is not None and "R090" in definitions.rules
            and growth is not None and global_growth is not None
        ):
            level, diff = grade_region_market_growth(definitions, growth, global_growth)
        region_rows.append({
            "region": region, "latest": latest_value, "growth": growth,
            "diff_to_global": diff, "level": level,
        })
    product_growth: dict[str, Decimal] = {}
    if len(years) > 1:
        for product in MARKET_PRODUCTS:
            previous_value = years[-2].by_product_gwh[product]
            if previous_value:
                product_growth[product] = (
                    (years[-1].by_product_gwh[product] / previous_value - 1) * 100
                )
    return {
        "years": ordered_years,
        "totals": totals,
        "yearly_growth": yearly_growth,
        "latest_year": latest_year,
        "global_growth": global_growth,
        "previous_growth": previous_growth,
        "slowdown": slowdown,
        "regions": region_rows,
        "product_growth": product_growth,
        "max_region_level": max(
            (row["level"] for row in region_rows if row["level"] is not None), default=None,
        ),
    }


def analyze_market_shipments(
    months: list[MarketShipmentMonth],
    definitions: "WorkbookDefinitions | None" = None,
    viewpoint: str = "总裁视角",
) -> dict:
    months = sorted(months, key=lambda item: item.month)
    vendors = list(months[0].vendor_gwh)
    cumulative = {
        vendor: sum((item.vendor_gwh[vendor] for item in months), Decimal(0))
        for vendor in vendors
    }
    ranked = sorted(vendors, key=lambda name: (-cumulative[name], name))
    top3 = ranked[:3]
    eve_present = "EVE" in vendors
    selected = list(top3)
    if eve_present and "EVE" not in selected:
        selected.append("EVE")

    def share(item: MarketShipmentMonth, name: str) -> Decimal | None:
        if name not in item.vendor_gwh or item.global_gwh == 0:
            return None
        return item.vendor_gwh[name] * 100 / item.global_gwh

    def rank_of(item: MarketShipmentMonth, name: str) -> int | None:
        if name not in item.vendor_gwh:
            return None
        ordered = sorted(item.vendor_gwh, key=lambda vendor: (-item.vendor_gwh[vendor], vendor))
        return ordered.index(name) + 1

    total_global = sum((item.global_gwh for item in months), Decimal(0))
    latest = months[-1]
    previous = months[-2] if len(months) > 1 else None
    recent = months[-3:]
    global_monthly_growth: list[dict] = []
    for earlier, current in zip(months, months[1:]):
        if earlier.global_gwh:
            global_monthly_growth.append({
                "month": current.month,
                "growth": (current.global_gwh / earlier.global_gwh - 1) * 100,
            })
    eve = None
    share_level = None
    if eve_present:
        latest_share = share(latest, "EVE")
        prev_share = share(previous, "EVE") if previous is not None else None
        share_change = (latest_share - prev_share) if (latest_share is not None and prev_share is not None) else None
        competitors = [name for name in top3 if name != "EVE"]
        gap = None
        prev_gap = None
        if competitors:
            best_competitor = max(competitors, key=lambda name: share(latest, name) or Decimal(0))
            best_share = share(latest, best_competitor)
            best_prev = share(previous, best_competitor) if previous is not None else None
            if latest_share is not None and best_share is not None:
                gap = best_share - latest_share
            if prev_share is not None and best_prev is not None:
                prev_gap = best_prev - prev_share
        gap_widened = bool(
            gap is not None and prev_gap is not None and gap > prev_gap
        )
        gap_change = (gap - prev_gap) if (gap is not None and prev_gap is not None) else None
        latest_rank = rank_of(latest, "EVE")
        prev_rank = rank_of(previous, "EVE") if previous is not None else None
        rank_dropped = bool(
            latest_rank is not None and prev_rank is not None and latest_rank > prev_rank
        )
        if definitions is not None and "R091" in definitions.rules and share_change is not None:
            share_level = grade_market_share(definitions, share_change, gap_widened)
        eve = {
            "latest_share": latest_share,
            "previous_share": prev_share,
            "share_change": share_change,
            "gap_to_top3": gap,
            "previous_gap": prev_gap,
            "gap_change": gap_change,
            "gap_widened": gap_widened,
            "rank": latest_rank,
            "previous_rank": prev_rank,
            "rank_dropped": rank_dropped,
            "recent_shares": [
                {"month": item.month, "share": share(item, "EVE"), "volume": item.vendor_gwh["EVE"]}
                for item in recent
            ],
            "latest_volume": latest.vendor_gwh["EVE"],
            "previous_volume": previous.vendor_gwh["EVE"] if previous is not None else None,
        }
    rising: list[dict] = []
    for vendor in vendors:
        if vendor == "EVE" or vendor in top3 or len(recent) < 2:
            continue
        values = [share(item, vendor) for item in recent]
        if all(value is not None for value in values) and values[-1] > values[0]:
            rising.append({
                "vendor": vendor, "shares": values,
                "latest_volume": recent[-1].vendor_gwh[vendor],
            })
    return {
        "months": months,
        "vendors": vendors,
        "cumulative": cumulative,
        "ranked": ranked,
        "top3": top3,
        "selected": selected,
        "eve_present": eve_present,
        "eve": eve,
        "share_level": share_level,
        "total_global": total_global,
        "recent": recent,
        "global_monthly_growth": global_monthly_growth,
        "rising": rising,
        "viewpoint": viewpoint,
    }


def build_market_forecast(
    years: list[MarketForecastYear],
    definitions: "WorkbookDefinitions | None" = None,
) -> dict:
    analysis = analyze_market_forecast(years, definitions)
    years = sorted(years, key=lambda item: item.year)
    totals = analysis["totals"]
    products = [
        {"年份": f"{item.year}年", "产品类型": product, "规模": _metric(item.by_product_gwh[product], "规模")}
        for product in MARKET_PRODUCTS for item in years
    ]
    regions = [
        {"区域": region, "年份": f"{item.year}年", "规模": _metric(item.by_region_gwh[region], "规模")}
        for region in [row["region"] for row in analysis["regions"]] for item in years
    ]
    regions.extend(
        {"区域": "总计", "年份": f"{year}年", "规模": _metric(volume, "规模")}
        for year, volume in totals.items()
    )
    first, last = years[0], years[-1]
    content = (
        f"**全球储能市场**预计由 {first.year} 年的 **{totals[first.year]:.2f} GWh** 变化至 "
        f"{last.year} 年的 **{totals[last.year]:.2f} GWh**。"
    )
    rates = [
        f"{current} 年 {analysis['yearly_growth'][current]:.1f}%"
        for current in analysis["years"] if current in analysis["yearly_growth"]
    ]
    if rates:
        content += "\n\n**全球同比增速** " + "、".join(rates) + "。"
    if analysis["global_growth"] is not None:
        content += (
            f"\n\n{last.year} 年全球同比增速 **{analysis['global_growth']:.1f}%**"
        )
        if analysis["slowdown"] is not None:
            if analysis["slowdown"] > 0:
                content += f"，较上年增速回落 **{analysis['slowdown']:.1f}** 个百分点"
            elif analysis["slowdown"] < 0:
                content += f"，较上年增速加快 **{abs(analysis['slowdown']):.1f}** 个百分点"
            else:
                content += "，较上年增速持平"
        content += "。"
    if analysis["product_growth"]:
        content += "\n\n**分产品场景** " + "、".join(
            f"{product} {product_growth:.1f}%"
            for product, product_growth in analysis["product_growth"].items()
        ) + "。"
    below = [row for row in analysis["regions"] if row["growth"] is not None and row["level"] in (2, 3, 4)]
    if below:
        content += "\n\n**增速低于全球均值的区域** " + "、".join(
            f"{row['region']} {row['growth']:.1f}%（低 {row['diff_to_global']:.1f} 个百分点，"
            f"{level_label(row['level'])}）"
            for row in below
        ) + "。"
    declines = [row for row in analysis["regions"] if row["growth"] is not None and row["growth"] < 0]
    if declines:
        content += "\n\n**规模回落的区域** " + "、".join(
            f"{row['region']} {row['growth']:.1f}%" for row in declines
        ) + "。"
    return {
        "title": "AI 分析 · 区域增长风险", "content": content,
        "datasets": {
            "grouped-bar": _dataset(MARKET_FORECAST_CARD, "grouped-bar", products),
            "pivotTable": _dataset(MARKET_FORECAST_CARD, "pivotTable", regions),
        },
    }


def build_market_share(
    months: list[MarketShipmentMonth],
    definitions: "WorkbookDefinitions | None" = None,
    viewpoint: str = "总裁视角",
) -> dict:
    analysis = analyze_market_shipments(months, definitions, viewpoint)
    months = analysis["months"]
    selected = analysis["selected"]
    shares, shipments = [], []
    for item in months:
        month = f"{int(item.month[-2:])}月"
        shipments.append({"月份": month, "厂商": "全球", "出货量": _metric(item.global_gwh, "出货量")})
        for name in selected:
            volume = item.vendor_gwh[name]
            share = (100 * volume / item.global_gwh).quantize(Decimal("0.01"))
            shares.append({"月份": month, "厂商": name, "份额": _metric(share, "份额")})
            shipments.append({"月份": month, "厂商": name, "出货量": _metric(volume, "出货量")})
    content = f"**全球出货** 本期累计 **{analysis['total_global']:g} GWh**。"
    if analysis["global_monthly_growth"]:
        content += "最近月份全球出货环比 " + "、".join(
            f"{row['month'][-2:]}月 {row['growth']:+.1f}%"
            for row in analysis["global_monthly_growth"][-3:]
        ) + "。"
    combined = "、".join(
        f"{name} **{analysis['cumulative'][name] * 100 / analysis['total_global']:.1f}%**"
        for name in analysis["selected"]
    ) if analysis["total_global"] else ""
    content += f"\n\n**累计出货份额**（截至本月）{combined}。"
    if analysis["eve_present"]:
        eve = analysis["eve"]
        if "EVE" not in analysis["top3"]:
            content += " EVE 不在累计出货 TOP3，已按规则与 TOP3 一并展示。"
        if eve["latest_share"] is not None:
            content += (
                f"\n\n**EVE 最近三个月份额** "
                + "、".join(
                    f"{row['month'][-2:]}月 {row['share']:.1f}%（{row['volume']:g} GWh）"
                    for row in eve["recent_shares"] if row["share"] is not None
                )
                + "；本月份额 "
                + f"**{eve['latest_share']:.2f}%**"
                + (f"，环比 {eve['share_change']:+.2f} 个百分点" if eve["share_change"] is not None else "")
                + "。"
            )
        if eve["gap_to_top3"] is not None:
            content += (
                f"与 TOP3 中最接近的竞争对手份额差 **{eve['gap_to_top3']:.2f} 个百分点**"
                + (f"，较上月变化 {eve['gap_change']:+.2f} 个百分点" if eve["gap_change"] is not None else "")
                + "。"
            )
        if eve["rank"] is not None:
            content += f"本月累计出货排名第 {eve['rank']} 位"
            if eve["rank_dropped"]:
                content += f"（上月第 {eve['previous_rank']} 位，排名下降）"
            content += "。"
        if analysis["share_level"] is not None:
            content += f"份额风险等级 **{level_label(analysis['share_level'])}**。"
    if analysis["rising"]:
        content += "\n\n**份额持续上升的其他友商** " + "、".join(
            f"{row['vendor']}（最近三个月 " + "→".join(f"{value:.1f}%" for value in row["shares"]) + "）"
            for row in analysis["rising"][:3]
        ) + "。"
    return {
        "title": "AI 分析", "content": content,
        "datasets": {
            "grouped-line": _dataset(MARKET_SHARE_CARD, "grouped-line", shares),
            "pivotTable": _dataset(MARKET_SHARE_CARD, "pivotTable", shipments),
        },
    }


def market_dimension_level(
    definitions: "WorkbookDefinitions | None",
    forecast: dict | None,
    shipments: dict | None,
    viewpoint: str,
) -> int | None:
    levels: list[int] = []
    if forecast:
        if forecast.get("max_region_level"):
            levels.append(forecast["max_region_level"])
        if shipments and shipments.get("eve"):
            eve = shipments["eve"]
            global_level = None
            slowdown = forecast.get("slowdown")
            share_change = eve.get("share_change")
            share_drop = max(-share_change, Decimal(0)) if share_change is not None else None
            rank_dropped = bool(eve.get("rank_dropped")) if viewpoint == "总裁视角" else False
            if (
                definitions is not None and "R089" in definitions.rules
                and (slowdown is not None or share_drop is not None)
            ):
                # R089: global growth slowdown / EVE share drop / (总裁视角) rank drop.
                global_level = grade_global_market(
                    definitions, slowdown, share_drop, rank_dropped,
                )
            elif slowdown is not None or share_drop is not None:
                axis: list[int] = []
                if slowdown is not None:
                    axis.append(1 if slowdown <= 0 else 2 if slowdown < 2 else 3 if slowdown <= 5 else 4)
                if share_drop is not None:
                    axis.append(1 if share_drop <= 0 else 2 if share_drop < 1 else 3 if share_drop <= 3 else 4)
                if rank_dropped:
                    axis.append(4)
                global_level = max(axis) if axis else None
            if global_level is not None:
                levels.append(global_level)
    if shipments and shipments.get("share_level"):
        levels.append(shipments["share_level"])
    return max(levels) if levels else None
