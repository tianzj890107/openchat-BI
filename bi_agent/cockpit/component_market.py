"""Build market analysis datasets and summaries from scoped business evidence."""
from __future__ import annotations

from decimal import Decimal
from typing import TYPE_CHECKING

from .component_contract import MARKET_DATASETS, MARKET_FORECAST_CARD, MARKET_PRODUCTS, MARKET_SHARE_CARD, MARKET_UNITS

if TYPE_CHECKING:
    from .component_publisher import MarketForecastYear, MarketShipmentMonth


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


def build_market_forecast(years: list[MarketForecastYear]) -> dict:
    years = sorted(years, key=lambda item: item.year)
    totals = {item.year: sum(item.by_product_gwh.values()) for item in years}
    products = [
        {"年份": f"{item.year}年", "产品类型": product, "规模": _metric(item.by_product_gwh[product], "规模")}
        for product in MARKET_PRODUCTS for item in years
    ]
    regions = [
        {"区域": region, "年份": f"{item.year}年", "规模": _metric(item.by_region_gwh[region], "规模")}
        for region in years[0].by_region_gwh for item in years
    ]
    regions.extend(
        {"区域": "总计", "年份": f"{year}年", "规模": _metric(volume, "规模")}
        for year, volume in totals.items()
    )
    first, last = years[0], years[-1]
    content = f"**全球储能市场**预计由 {first.year} 年的 **{totals[first.year]:.2f} GWh** 变化至 {last.year} 年的 **{totals[last.year]:.2f} GWh**。"
    rates = [f"{current} 年 {100 * (totals[current] / totals[previous] - 1):.1f}%"
             for previous, current in zip(totals, list(totals)[1:]) if totals[previous]]
    if rates:
        content += "\n\n**全球同比增速** " + "、".join(rates) + "。"
    declines = [f"{region} {last.year} 年同比下降 {100 * (1 - value / years[-2].by_region_gwh[region]):.1f}%"
                for region, value in last.by_region_gwh.items()
                if len(years) > 1 and value < years[-2].by_region_gwh[region]]
    if declines:
        content += "\n\n**末年同比下降区域** " + "、".join(declines) + "。"
    return {
        "title": "AI 分析 · 区域增长风险", "content": content,
        "datasets": {
            "grouped-bar": _dataset(MARKET_FORECAST_CARD, "grouped-bar", products),
            "pivotTable": _dataset(MARKET_FORECAST_CARD, "pivotTable", regions),
        },
    }


def build_market_share(months: list[MarketShipmentMonth]) -> dict:
    months = sorted(months, key=lambda item: item.month)
    vendors = sorted(months[0].vendor_gwh, key=lambda name: (-sum(item.vendor_gwh[name] for item in months), name))[:3]
    shares, shipments = [], []
    for item in months:
        month = f"{int(item.month[-2:])}月"
        shipments.append({"月份": month, "厂商": "全球", "出货量": _metric(item.global_gwh, "出货量")})
        for name in vendors:
            volume = item.vendor_gwh[name]
            share = (100 * volume / item.global_gwh).quantize(Decimal("0.01"))
            shares.append({"月份": month, "厂商": name, "份额": _metric(share, "份额")})
            shipments.append({"月份": month, "厂商": name, "出货量": _metric(volume, "出货量")})
    total = sum(item.global_gwh for item in months)
    recent = months[-3:]
    recent_total = sum(item.global_gwh for item in recent)
    volumes = "、".join(f"{item.global_gwh:g}" for item in recent)
    combined = "、".join(f"{name} **{100 * sum(item.vendor_gwh[name] for item in recent) / recent_total:.1f}%**"
                        for name in vendors)
    content = (
        f"**全球出货** 本期累计 **{total:g} GWh**，最近 {len(recent)} 个月分别为 {volumes} GWh。\n\n"
        f"**TOP3 厂商** 最近 {len(recent)} 个月按累计出货量计算的份额分别为 {combined}。"
    )
    return {
        "title": "AI 分析", "content": content,
        "datasets": {
            "grouped-line": _dataset(MARKET_SHARE_CARD, "grouped-line", shares),
            "pivotTable": _dataset(MARKET_SHARE_CARD, "pivotTable", shipments),
        },
    }
