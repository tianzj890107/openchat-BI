"""Shared formatting and classification helpers for Cockpit card builders."""
from __future__ import annotations

from decimal import Decimal

from .component_rules import level_label

STRATEGIC_TIERS = {"战略大客户", "战略客户"}
KEY_TIERS = {"核心大客户", "重要大客户", "重点客户", "产品线大客户"}
BIG_TIERS = STRATEGIC_TIERS | KEY_TIERS
TIER_GROUPS = {
    "战略大客户": "战略客户",
    "战略客户": "战略客户",
    "核心大客户": "战略客户",
    "重要大客户": "重点客户",
    "重点客户": "重点客户",
    "产品线大客户": "重点客户",
    "一般客户": "一般客户",
}
CUSTOMER_GROUP_ORDER = ("战略客户", "重点客户", "一般客户")
PRODUCT_TYPE_ORDER = ("电芯", "PACK", "其他")
REGION_ORDER = ("国内", "海外")
DEPARTMENT_ORDER = ("运营商销售部", "集成商销售部")
LOST_REASON_ENUM = (
    "价格原因", "交付原因", "产品性能原因", "质保原因",
    "立项不通过", "无合适产品", "商机重复创建", "其他",
)
UNKNOWN_REASON = "待核验"


def dec(value) -> Decimal:
    return value if isinstance(value, Decimal) else Decimal(str(value))


def num(value: Decimal | None, digits: int = 1) -> str:
    if value is None:
        return "—"
    fmt = f"{{:.{digits}f}}"
    return fmt.format(value)


def signed(value: Decimal | None, digits: int = 1) -> str:
    if value is None:
        return "—"
    fmt = f"{{:+.{digits}f}}"
    return fmt.format(value)


def pct(part: Decimal | None, total: Decimal | None, digits: int = 1) -> Decimal | None:
    if part is None or total is None or total == 0:
        return None
    return part * 100 / total


def cell(value: Decimal | None, unit: str, digits: int | None = None):
    if value is None:
        return "—"
    places = digits if digits is not None else (1 if unit == "%" else 2)
    if unit == "%":
        formatted = f"{value:.{places}f}"
    else:
        formatted = f"{value:,.{places}f}".rstrip("0").rstrip(".")
        if not formatted:
            formatted = "0"
    number = int(value) if value == value.to_integral_value() else float(value)
    return {"value": number, "unit": unit, "formatValue": formatted}


def metric(value: Decimal | Decimal | None, unit: str, fmt: str | None = None, digits: int = 2) -> dict:
    if value is None:
        return {"value": None, "unit": unit, "formatValue": "—"}
    formatted = fmt.format(value) if fmt else f"{value:.{digits}f}"
    number = int(value) if value == value.to_integral_value() else float(value)
    return {"value": number, "unit": unit, "formatValue": formatted}


def level_title(level: int | None) -> str:
    return level_label(level)


def tier_group(tier: str) -> str:
    return TIER_GROUPS.get(tier, "一般客户")


def big_tier(tier: str) -> bool:
    return tier in BIG_TIERS


def normalize_reason(reason: str) -> str:
    return reason if reason in LOST_REASON_ENUM else UNKNOWN_REASON


def slot(code: str, field_type: str, **extra) -> dict:
    return {"identifierCode": code, "label": code, "fieldType": field_type, **extra}


def table(fields: list[str], measures: set[str], rows: list[dict]) -> dict:
    return {"slots": {"tableFields": [
        slot(field, "Indicator" if field in measures else "Dimension") for field in fields
    ]}, "rows": rows}


def reason_hints(definitions, risk_codes: list[str], limit: int = 3) -> str:
    """Names of ontology causes linked to the given risk codes, for 待核实 hints."""
    found: list[str] = []
    for code, row in definitions.causes.items():
        linked = str(row.get("关联风险", ""))
        if any(risk in linked for risk in risk_codes):
            name = str(row.get("根因名称") or "").strip()
            if name and name not in found:
                found.append(name)
        if len(found) >= limit:
            break
    return "、".join(found)
