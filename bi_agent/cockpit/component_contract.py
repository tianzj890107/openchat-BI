"""Shared identities and adapters for the front-end component contract."""
from __future__ import annotations

import re
from decimal import Decimal


ANALYSIS_CARD_ID = "opportunity-order-delivery-analysis"
LEGACY_ANALYSIS_NODES = {
    "opportunity-analysis": ("2109840325158682625", "商机"),
    "order-analysis": ("2109840573998350338", "订单"),
    "delivery-analysis": ("2109840696539136002", "交付"),
}
ANALYSIS_STORAGE_IDS = {node_id: card_id for card_id, (node_id, _) in LEGACY_ANALYSIS_NODES.items()}

INSIGHT_TEMPLATES = {
    "growth-insight": {
        "market": "2130840254333915137",
        "customer": "2130841647564263425",
        "opportunity": "2130853939575308289",
        "launch": "2130861804440567810",
    },
    "conversion-insight": {
        "opp-acquire": "2130905319807696898",
        "tech-exchange": "2130908147276103681",
        "quote": "2130909103501918210",
        "solution-push": "2130910624956334082",
        "bid": "2130911646344855553",
        "contract-sign": "2130912652461916161",
    },
}

CUSTOMER_SUMMARIES = {"strategic-customers-summary", "key-customers-summary", "no-opportunity-summary"}
CUSTOMER_METRICS = {
    "规划目标(MWh)": "规划目标",
    "已签单商机预测(MWh)": "已签单商机预测 (GWh／亿元)",
    "未签单商机预测(MWh)": "未签单商机预测 (GWh／亿元)",
    "商机预测合计(MWh)": "商机预测合计",
    "目标差距(MWh)": "目标差距",
    "覆盖率": "覆盖率 (已签／未签／总)",
    "已下单(MWh)": "已下单",
    "订单缺口(MWh)": "订单缺口",
}
CHILD_METRICS = {"本年预测电量（MWh）": "电量", "本年预测金额（万元）": "预测金额"}
CUSTOMER_FIELDS = (
    "客户", "客户分级", *CUSTOMER_METRICS, "销售代表", "风险提示",
)
CHILD_FIELDS = (
    "商机 ID", "客户", "项目名称", "所属销售中心", "产品类型", "电芯型号",
    *CHILD_METRICS, "所处阶段", "销售代表",
)


def _value(value, default_unit: str, target_unit: str) -> Decimal | None:
    if isinstance(value, dict):
        unit = value.get("unit") or default_unit
        value = value.get("value")
    else:
        unit = default_unit
    match = re.fullmatch(r"\s*([-−+]?\d[\d,]*(?:\.\d+)?)\s*(GWh|MWh|亿元|万元|元|%)?\s*", str(value))
    if not match:
        return None
    number = Decimal(match[1].replace(",", "").replace("−", "-"))
    source_unit = match[2] or unit
    if source_unit == target_unit:
        return number
    factor = {("GWh", "MWh"): 1000, ("亿元", "万元"): 10000, ("元", "万元"): Decimal("0.0001")}
    multiplier = factor.get((source_unit, target_unit))
    return number * multiplier if multiplier is not None else None


def _cell(value: Decimal | None, unit: str):
    if value is None:
        return "—"
    formatted = f"{value:,.1f}" if unit == "%" else f"{value:,.4f}".rstrip("0").rstrip(".")
    return {"value": int(value) if value == value.to_integral_value() else float(value),
            "unit": unit, "formatValue": formatted}


def _slots(fields, measures):
    return {"tableFields": [
        {"identifierCode": field, "label": field, "fieldType": "Indicator" if field in measures else "Dimension"}
        for field in fields
    ]}


def _forecast_item(row: dict) -> dict:
    item = {key: value for key, value in row.items() if key not in CHILD_METRICS.values()}
    for field, old in CHILD_METRICS.items():
        unit, old_unit = ("MWh", "GWh") if field.endswith("（MWh）") else ("万元", "万元")
        value = _value(item.get(field), unit, unit) if field in item else _value(row.get(old), old_unit, unit)
        item[field] = _cell(value, unit)
    return item


def _customer_item(row: dict) -> dict:
    values = {}
    for field, old in CUSTOMER_METRICS.items():
        if field == "覆盖率":
            continue
        value = row.get(old)
        if old in ("已签单商机预测 (GWh／亿元)", "未签单商机预测 (GWh／亿元)") and isinstance(value, str):
            value = re.split(r"[/／]", value, maxsplit=1)[0]
        values[field] = _value(row[field], "MWh", "MWh") if field in row else _value(value, "GWh", "MWh")
    target, forecast = values["规划目标(MWh)"], values["商机预测合计(MWh)"]
    coverage = _value(row.get("覆盖率"), "%", "%")
    if target is not None and forecast is not None:
        if "目标差距(MWh)" not in row:
            values["目标差距(MWh)"] = target - forecast
        if "覆盖率" not in row:
            coverage = forecast * 100 / target if target else None
    current = {key: value for key, value in row.items() if key not in CUSTOMER_METRICS.values()}
    current.update({field: _cell(value, "MWh") for field, value in values.items()})
    current["覆盖率"] = _cell(coverage, "%")
    if current.get("风险提示") in {"尚无商机", "无商机"}:
        current["风险提示"] = "本年无预测"
    current["商机列表"] = [_forecast_item(item) for item in (row.get("商机列表") or [])]
    return current


def _customer_content(content: str) -> str:
    def scale(match):
        value = Decimal(match[1].replace(",", "")) * 1000
        return f"{value:,.3f}".rstrip("0").rstrip(".") + " MWh"

    return re.sub(r"(\d[\d,]*(?:\.\d+)?)\s*GWh", scale, content).replace("尚无商机", "本年无预测")


def adapt_component_data(card_id: str, data: dict) -> dict:
    """Adapt earlier publications without changing their date/view or source rows."""
    if templates := INSIGHT_TEMPLATES.get(card_id):
        return {**data, "items": [
            {**item, "templateId": templates[item["id"]]}
            if isinstance(item, dict) and item.get("id") in templates else item
            for item in data.get("items", [])
        ]}
    if card_id not in CUSTOMER_SUMMARIES:
        return data
    datasets = data.get("datasets") or {}
    table = datasets.get("table")
    if not isinstance(table, dict) or not isinstance(table.get("rows"), list):
        return data
    children = table.get("children") or {}
    updated = {
        **table,
        "slots": {**table.get("slots", {}), **_slots(CUSTOMER_FIELDS, CUSTOMER_METRICS)},
        "children": {
            **children,
            "slots": {**children.get("slots", {}), **_slots(CHILD_FIELDS, CHILD_METRICS)},
        },
        "rows": [_customer_item(row) for row in table["rows"]],
    }
    return {**data, "content": _customer_content(data.get("content", "")),
            "datasets": {**datasets, "table": updated}}
