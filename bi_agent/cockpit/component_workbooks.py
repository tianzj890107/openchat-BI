"""Local semantic definitions for the first-phase component publisher."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .component_contract import (
    ANALYSIS_CARD_ID, MARKET_FORECAST_CARD, MARKET_SHARE_CARD, PLAN_DEVIATION_CARD, SHIPMENT_CONFIRMATION_CARD,
)

VIEW_WORKBOOKS = {
    "总裁视角": (
        "本体元模型模板-v.0.0.2-总裁一阶段业务语义-20261211.xlsx",
        "储小策分析需求说明书_总裁视角_V1.6.xlsx",
    ),
    "产品部视角": (
        "本体元模型-产品部一阶段差异补充-20261211.xlsx",
        "储小策分析需求说明书_产品部视角_V1.6.xlsx",
    ),
}

# A requirement can feed several API components. Earlier prototype-only components
# have no matching V1.6 requirement and may keep serving their existing samples.
CARD_REQUIREMENTS = {
    "overview-risks": ("HOME-01", "HOME-02"),
    "growth-summary": ("HOME-01",),
    MARKET_FORECAST_CARD: ("HOME-01",),
    MARKET_SHARE_CARD: ("HOME-01",),
    "conversion-summary": ("HOME-02",),
    "sales-shipment-summary": ("OV-01",),
    "strategic-customers-summary": ("OPP-02",),
    "key-customers-summary": ("OPP-02",),
    "no-opportunity-summary": ("OPP-02",),
    "average-price-trend": ("ORD-01",),
    "red-zone-average-price-trend": ("ORD-01",),
    "key-customer-sales-price-trend": ("ORD-01",),
    "product-mix-summary": ("ORD-02",),
    "customer-mix-summary": ("ORD-02",),
    "regional-sales-mix-summary": ("ORD-02",),
    PLAN_DEVIATION_CARD: ("DEL-02",),
    "plan-deviation-summary": ("DEL-01",),
    "capacity-deviation-summary": ("DEL-01",),
    "opportunity-conversion-details": ("OPP-03",),
    "opportunity-loss-details": ("OPP-03",),
    "growth-insight": ("HOME-01",),
    "conversion-insight": ("HOME-02",),
    ANALYSIS_CARD_ID: ("OPP-01", "OPP-02", "OPP-03", "ORD-01", "ORD-02", "DEL-01", "DEL-02"),
    SHIPMENT_CONFIRMATION_CARD: ("DEL-02",),
}


@dataclass(frozen=True)
class WorkbookDefinitions:
    terms: dict[str, dict]
    rules: dict[str, dict]
    risks: dict[str, dict]
    causes: dict[str, dict]
    metrics: tuple[dict, ...]
    requirements: tuple[dict, ...]

    def analysis_directions(self, code: str) -> list[str]:
        return [
            str(row["AI 分析方向"])
            for row in self.requirements
            if row["卡片编码"] == code and row["AI 分析方向"]
        ]


def _sheet(book, sheet: str, required: set[str]) -> list[dict]:
    if sheet not in book:
        raise ValueError(f"{book.path or '工作簿'}缺少工作表 {sheet}")
    rows = book[sheet].values
    header = tuple(str(name).strip() if name else "" for name in next(rows, ()))
    if not required.issubset(header):
        raise ValueError(f"{sheet} 缺少列：{'、'.join(sorted(required - set(header)))}")
    return [
        {key: value for key, value in zip(header, row) if key}
        for row in rows
        if row and row[0] is not None
    ]


def _index(rows: list[dict], key: str) -> dict[str, dict]:
    codes = [str(row[key]).strip() for row in rows]
    if len(codes) != len(set(codes)) or "" in codes:
        raise ValueError(f"{key} 为空或重复")
    return dict(zip(codes, rows))


def load_definitions(directory: Path, viewpoint: str) -> WorkbookDefinitions:
    from openpyxl import load_workbook

    ontology_name, requirements_name = VIEW_WORKBOOKS[viewpoint]
    book = load_workbook(directory / ontology_name, read_only=True, data_only=True)
    try:
        terms = _index(_sheet(book, "业务术语", {"术语编码", "术语名称"}), "术语编码")
        rules = _index(_sheet(book, "业务规则", {"规则编码", "规则表达式"}), "规则编码")
        risks = _index(_sheet(book, "风险", {"风险库编码", "风险名称"}), "风险库编码")
        causes = _index(_sheet(book, "根因", {"根因库编码", "根因名称", "关联风险"}), "根因库编码")
    finally:
        book.close()
    book = load_workbook(directory / requirements_name, read_only=True, data_only=True)
    try:
        metrics = _sheet(book, "01-看板需求", {"子模块", "涉及指标", "维度"})
        requirements = _sheet(book, "02-AI分析需求", {"卡片编码", "AI 分析方向"})
    finally:
        book.close()
    expected = {code for codes in CARD_REQUIREMENTS.values() for code in codes}
    if absent := expected - {row["卡片编码"] for row in requirements}:
        raise ValueError(f"分析需求缺少编码：{'、'.join(sorted(absent))}")
    return WorkbookDefinitions(terms, rules, risks, causes, tuple(metrics), tuple(requirements))
