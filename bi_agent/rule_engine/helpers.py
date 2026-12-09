"""Helpers a rule script or output template may call.

They are pure functions with the wording the cockpit cards already use, so a
migrated rule renders exactly the text the hard-coded rule rendered.
"""
from __future__ import annotations

import math
from decimal import Decimal


def num(value):
    """A finite float, or None (bool, blank, text and NaN are not numbers)."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float, Decimal)):
        number = float(value)
    else:
        text = str(value).strip().replace(",", "")
        if not text:
            return None
        try:
            number = float(text)
        except ValueError:
            return None
    return number if math.isfinite(number) else None


def div(part, total):
    part, total = num(part), num(total)
    if part is None or not total:
        return None
    return part / total


def total(values):
    """Sum of the numbers in ``values``; None when there is none (rounded to 6 places)."""
    found = [num(value) for value in values or []]
    found = [value for value in found if value is not None]
    return round(sum(found), 6) if found else None


def power(base, exponent):
    base, exponent = num(base), num(exponent)
    if base is None or exponent is None or abs(exponent) > 64:
        return None
    return base ** exponent


def pct(value, digits=1):
    """0–1 ratio as a percentage text: 0.1234 → “12.3%”; None → “—”."""
    value = num(value)
    return "—" if value is None else f"{value * 100:.{int(digits)}f}%"


def fmt(value, unit=""):
    """Number with thousands separators and trailing zeros removed, plus unit."""
    value = num(value)
    if value is None:
        return "—"
    text = f"{value:,.2f}".rstrip("0").rstrip(".") if abs(value) < 1e6 else f"{value:,.0f}"
    return f"{text} {unit}".strip()


def fixed(value, digits=2, default="—"):
    """Fixed decimals: fixed(3.14159, 2) → “3.14”."""
    value = num(value)
    return default if value is None else f"{value:.{int(digits)}f}"


def month_span(first, last):
    """“1—9月” / “10—12月” / “10月”; empty when the span is empty."""
    first, last = int(first), int(last)
    if first > last:
        return ""
    return f"{first}月" if first == last else f"{first}—{last}月"


def volume_phrase(label, value, unit, count=None, missing=None):
    """Forecast wording: the value, or “待核实” when no opportunity has one."""
    value = num(value)
    if value is None or (count and missing is not None and missing >= count):
        return f"预测{label}待核实"
    return f"预测{label} {value:.2f} {unit}"


def text(value):
    """Trimmed text; None → empty string."""
    return str(value).strip() if value is not None else ""


def first(values, default=None):
    for value in values or []:
        if value is not None:
            return value
    return default


PUBLIC = dict(num=num, div=div, total=total, power=power, pct=pct, fmt=fmt, fixed=fixed,
              month_span=month_span, volume_phrase=volume_phrase, first=first, text=text)

DOC = {
    "num(x)": "转成有限浮点数；None、布尔、空白、非数字和 NaN 返回 None",
    "div(a, b)": "a ÷ b；任一缺失或 b 为 0 返回 None",
    "total(list)": "忽略 None 求和并保留 6 位小数；全部缺失返回 None",
    "power(a, b)": "乘方（脚本中不允许 ** 运算符）",
    "pct(x, digits=1)": "0～1 比例转百分比文本：0.1234 → 12.3%；None → —",
    "fmt(x, unit='')": "千分位、去掉末尾 0 并加单位：fmt(12.5, '亿元') → 12.5 亿元；None → —",
    "fixed(x, digits=2)": "固定小数位文本：fixed(3.14159) → 3.14；None → —",
    "month_span(a, b)": "月份区间：month_span(1, 9) → 1—9月；a > b 返回空串",
    "volume_phrase(label, value, unit, count, missing)": "预测量措辞：预测金额 1.23 亿元；全部缺失时为 预测金额待核实",
    "first(list)": "第一个非 None 值",
    "text(x)": "去掉首尾空白的文本；None → 空串",
}
