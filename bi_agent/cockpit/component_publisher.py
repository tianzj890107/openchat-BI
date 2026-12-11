"""Compute first-phase card facts from a dated business evidence snapshot."""
from __future__ import annotations

import re
from collections import defaultdict
from datetime import date
from decimal import Decimal
from typing import Annotated, Callable, Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator

from ..web.conversation_pg import PgConfig
from .component_contract import (
    MARKET_FORECAST_CARD,
    MARKET_PRODUCTS,
    MARKET_SHARE_CARD,
    PLAN_AMOUNT_FIELDS,
    PLAN_DEVIATION_CARD,
    SHIPMENT_CONFIRMATION_CARD,
    SHIPMENT_POWER_FIELD,
)
from .component_market import build_market_forecast, build_market_share
from .component_results import ComponentFilter, ComponentPublication, ComponentRequest, Viewpoint, publish_components
from .component_workbooks import WorkbookDefinitions


Amount = Annotated[Decimal, Field(ge=0, allow_inf_nan=False)]
Dimension = Literal["market", "customer", "opportunity", "launch"]
GROWTH_DIMENSIONS = {
    "market": "F003", "customer": "F004", "opportunity": "F005", "launch": "F006",
}
LEVEL_LABELS = {1: "L1（低）", 2: "L2（中）", 3: "L3（高）", 4: "L4（重大）"}
MONTH = r"^[0-9]{4}-(0[1-9]|1[0-2])$"


class EvidenceModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Observation(EvidenceModel):
    id: str = Field(min_length=1)
    dimension: Dimension
    label: str = Field(min_length=1, max_length=96)
    value: Decimal = Field(allow_inf_nan=False)
    unit: str = Field(min_length=1, max_length=20)
    candidate_causes: list[str] = Field(default_factory=list)


class GrowthEvidence(EvidenceModel):
    forecast_gwh: Amount
    annual_target_gwh: Amount
    observations: list[Observation] = Field(default_factory=list)


class UnshippedOrder(EvidenceModel):
    order_id: str = Field(min_length=1)
    customer: str = Field(min_length=1)
    name: str = Field(min_length=1)
    region: str
    department: str
    application: str
    product_type: str
    model: str
    planned_mwh: Amount
    planned_date: date
    pending_yuan: Amount
    salesperson: str


class PlanFact(EvidenceModel):
    month: str = Field(pattern=MONTH)
    model: str = Field(min_length=1)
    customer: str = Field(min_length=1)
    actual_yuan: Amount
    target_yuan: Amount


class DeliveryEvidence(EvidenceModel):
    sales_yuan: Amount
    unshipped_orders: list[UnshippedOrder]
    plan: list[PlanFact]


class MarketForecastYear(EvidenceModel):
    year: int = Field(ge=1, le=9999)
    by_product_gwh: dict[str, Amount]
    by_region_gwh: dict[str, Amount] = Field(min_length=1)


class MarketShipmentMonth(EvidenceModel):
    month: str = Field(pattern=MONTH)
    global_gwh: Annotated[Decimal, Field(gt=0, allow_inf_nan=False)]
    vendor_gwh: dict[str, Amount] = Field(min_length=3)


class ComponentEvidence(EvidenceModel):
    source_revision: str = Field(min_length=1)
    viewpoint: Literal["总裁视角", "产品部视角"]
    filters: list[ComponentFilter] = Field(min_length=1, max_length=64)
    as_of: date
    captured_at: AwareDatetime
    growth: GrowthEvidence | None = None
    delivery: DeliveryEvidence | None = None
    market_forecast: list[MarketForecastYear] = Field(default_factory=list)
    market_shipments: list[MarketShipmentMonth] = Field(default_factory=list)

    @property
    def period_filter(self) -> ComponentFilter:
        matches = [
            item for item in self.filters
            if item.identifierCode in ("time", "YWLN_D044")
            and (item.operator.code, item.operator.type, item.valueType) == ("BETWEEN", "DATE", "ABSOLUTE")
        ]
        if len(matches) != 1:
            raise ValueError("需要唯一的年度或日期区间筛选")
        return matches[0]

    @property
    def period(self) -> tuple[date, date]:
        begin, end = map(date.fromisoformat, self.period_filter.value)
        return begin, end

    @model_validator(mode="after")
    def check_scope(self):
        begin, end = self.period
        dated_evidence = self.growth or self.delivery or self.market_shipments
        if not (dated_evidence or self.market_forecast):
            raise ValueError("缺少卡片证据")
        if dated_evidence and self.as_of < begin:
            raise ValueError("观察日早于查询期")
        if self.growth is not None:
            ids = [row.id for row in self.growth.observations]
            if len(ids) != len(set(ids)):
                raise ValueError("增长证据 ID 重复")
        if self.delivery is not None:
            cutoff = min(end, self.as_of)
            orders = self.delivery.unshipped_orders
            if len({row.order_id for row in orders}) != len(orders):
                raise ValueError("未按计划出货订单须按订单去重")
            if any(not begin <= row.planned_date <= cutoff or row.planned_date >= self.as_of for row in orders):
                raise ValueError("未按计划出货订单的计划日须处于筛选期且早于观察日")
            plans = self.delivery.plan
            if len({(row.month, row.model, row.customer) for row in plans}) != len(plans):
                raise ValueError("计划偏差证据的月份、型号和客户组合重复")
            if {row.month for row in plans} != _months(begin, cutoff):
                raise ValueError("计划偏差证据须覆盖查询期内截至观察日的全部月份")
        if self.market_forecast:
            _validate_market_forecast(self.market_forecast)
        if self.market_shipments:
            _validate_market_shipments(self.market_shipments, begin, end, self.as_of)
        return self


def _validate_market_forecast(rows: list[MarketForecastYear]) -> None:
    years = sorted(row.year for row in rows)
    if years != list(range(years[0], years[-1] + 1)):
        raise ValueError("市场规模预测年份须连续且唯一")
    regions = rows[0].by_region_gwh.keys()
    if any(not region.strip() for region in regions) or regions & {"全球", "总计"}:
        raise ValueError("市场区域明细不能包含空区域或全球汇总")
    for row in rows:
        if row.by_product_gwh.keys() != set(MARKET_PRODUCTS) or row.by_region_gwh.keys() != regions:
            raise ValueError("各年须提供完整产品类型及相同区域范围")
        difference = abs(sum(row.by_product_gwh.values()) - sum(row.by_region_gwh.values()))
        rounding = Decimal("0.005") * (len(MARKET_PRODUCTS) + len(regions))
        if difference > rounding:
            raise ValueError(f"{row.year} 年按产品类型和区域的全球规模合计不一致")


def _validate_market_shipments(rows: list[MarketShipmentMonth], begin: date, end: date, as_of: date) -> None:
    months = {row.month for row in rows}
    if begin.year != end.year or len(rows) != len(months) or months != _months(begin, min(end, as_of)):
        raise ValueError("市场份额须覆盖单一年度查询期内截至观察日的全部月份，每月一条")
    vendors = rows[0].vendor_gwh.keys()
    if "全球" in vendors or any(not vendor.strip() for vendor in vendors):
        raise ValueError("厂商名称不能使用全球汇总或空值")
    for row in rows:
        if row.vendor_gwh.keys() != vendors or sum(row.vendor_gwh.values()) > row.global_gwh:
            raise ValueError("各月须提供相同厂商范围，且厂商出货合计不得超出当月全球出货量")


def _months(begin: date, end: date) -> set[str]:
    return {
        f"{year:04d}-{month:02d}"
        for year in range(begin.year, end.year + 1)
        for month in range(1, 13)
        if (begin.year, begin.month) <= (year, month) <= (end.year, end.month)
    }


class Interpretation(EvidenceModel):
    observation_ids: list[str] = Field(default_factory=list)
    causes: dict[str, list[str]] = Field(default_factory=dict)


Interpreter = Callable[[dict], Interpretation]


def _rule(definitions: WorkbookDefinitions, code: str) -> str:
    expression = definitions.rules.get(code, {}).get("规则表达式")
    if not isinstance(expression, str) or not expression.strip():
        raise ValueError(f"本体规则 {code} 缺少可执行口径")
    return re.sub(r"\s+", "", expression)


def _growth_boundaries(definitions: WorkbookDefinitions) -> tuple[Decimal, Decimal, Decimal]:
    formula = _rule(definitions, "R017")
    groups = re.fullmatch(
        r"L1覆盖率≥([0-9.]+)%／L2([0-9.]+)%≤覆盖率＜([0-9.]+)%／"
        r"L3([0-9.]+)%≤覆盖率＜([0-9.]+)%／L4覆盖率＜([0-9.]+)%",
        _rule(definitions, "R054"),
    )
    if "商机预测电量÷年度出货量目标×100%" not in formula or groups is None:
        raise ValueError("R017/R054 与已实现的覆盖率公式或分档格式不一致")
    high, middle, next_high, low, next_middle, next_low = map(Decimal, groups.groups())
    if (high, middle, low) != (next_high, next_middle, next_low) or not high > middle > low >= 0:
        raise ValueError("R054 风险分档不能连续覆盖")
    return high, middle, low


def _delivery_boundaries(definitions: WorkbookDefinitions) -> tuple[Decimal, Decimal, Decimal]:
    rule = _rule(definitions, "R081")
    groups = re.search(
        r"0≤p<([0-9.]+)→L1；([0-9.]+)≤p<([0-9.]+)→L2；"
        r"([0-9.]+)≤p≤([0-9.]+)→L3；p>([0-9.]+)→L4",
        rule,
    )
    if groups is None or "未按计划出货金额÷同期累计销售额实绩×100%" not in rule:
        raise ValueError("R081 与已实现的待确认收入分档格式不一致")
    low, next_low, middle, next_middle, high, next_high = map(Decimal, groups.groups())
    if (low, middle, high) != (next_low, next_middle, next_high) or not 0 < low < middle < high:
        raise ValueError("R081 风险分档不能连续覆盖")
    if "观察日−计划出货日" not in _rule(definitions, "R043"):
        raise ValueError("R043 已改变滞留天数口径")
    plan = _rule(definitions, "R073")
    if not all(part in plan for part in ("出货实绩金额−销售目标金额", "max(−Δ,0)", "max(Δ,0)")):
        raise ValueError("R073 已改变计划偏差取数口径")
    return low, middle, high


def _metric(value: Decimal, unit: str) -> dict:
    return {"value": float(value), "unit": unit, "formatValue": f"{value:,.2f}"}


def _selection(growth, definitions, interpret):
    options = {}
    for row in growth.observations:
        risk_code = GROWTH_DIMENSIONS[row.dimension]
        candidates = {}
        for code in row.candidate_causes:
            cause = definitions.causes.get(code, {})
            if risk_code not in re.findall(r"F[0-9]+", str(cause.get("关联风险", ""))):
                raise ValueError(f"候选根因 {code} 未关联风险 {risk_code}")
            candidates[code] = cause["根因名称"]
        options[row.id] = {
            "dimension": row.dimension, "label": row.label, "value": str(row.value),
            "unit": row.unit, "candidate_causes": candidates,
        }
    if interpret is None or not options:
        return Interpretation(observation_ids=list(options)), options
    chosen = Interpretation.model_validate(interpret({
        "analysis_directions": definitions.analysis_directions("HOME-01"),
        "observations": options,
    }))
    ids = chosen.observation_ids
    if len(ids) != len(set(ids)) or not set(ids) <= options.keys():
        raise ValueError("Agent 返回重复或未知的证据")
    for evidence_id, causes in chosen.causes.items():
        if evidence_id not in ids or not set(causes) <= options[evidence_id]["candidate_causes"].keys():
            raise ValueError("Agent 返回未受该条证据支持的候选根因")
    return chosen, options


def _growth(evidence, definitions, interpret):
    growth = evidence.growth
    high, middle, low = _growth_boundaries(definitions)
    coverage = growth.forecast_gwh * 100 / growth.annual_target_gwh if growth.annual_target_gwh else None
    level = None
    if coverage is not None:
        level = 4 - sum(coverage >= boundary for boundary in (high, middle, low))
    status = f"覆盖年度出货目标 **{coverage:.1f}%**（储备建议值 {high}%）。" if coverage is not None else "年度出货目标为零，覆盖率待评估。"
    fact = f"有效商机预测 **{growth.forecast_gwh:.2f} GWh**，{status}"
    result, options = _selection(growth, definitions, interpret)
    selected = result.observation_ids
    items = []
    for dimension, code in GROWTH_DIMENSIONS.items():
        ids = [row for row in selected if options[row]["dimension"] == dimension]
        findings = [f"{options[row]['label']} {options[row]['value']} {options[row]['unit']}" for row in ids]
        hypotheses = list(dict.fromkeys(
            options[row]["candidate_causes"][cause] for row in ids for cause in result.causes.get(row, [])
        ))
        title = definitions.risks[code]["风险名称"]
        item = {
            "id": dimension, "title": f"【{title}】",
            "levelLabel": LEVEL_LABELS[level] if dimension == "opportunity" and level else "待评估",
            "confidence": "待评估",
            "risk": fact if dimension == "opportunity" else "；".join(findings) or "暂无对应业务证据。",
            "rootCause": "待核查：" + "、".join(hypotheses) if hypotheses else "暂无可核验的根因证据。",
        }
        if dimension == "opportunity" and level is not None:
            item["level"] = level
        items.append(item)
    supplemental = [
        f"{options[row]['label']} {options[row]['value']} {options[row]['unit']}" for row in selected[:6]
    ]
    content = "\n\n".join([fact, "；".join(supplemental)]) if supplemental else fact
    return [
        ("growth-summary", "ai-summary-card", {"title": "AI 总结", "content": content}),
        ("growth-insight", "ai-risk-insight-cards", {"items": items}),
    ]


def _delivery(evidence, definitions):
    low, middle, high = _delivery_boundaries(definitions)
    delivery = evidence.delivery
    overdue = sorted(delivery.unshipped_orders, key=lambda order: (order.planned_date, order.order_id))
    pending = sum((order.pending_yuan for order in overdue), Decimal(0))
    revenue_ratio = pending * 100 / delivery.sales_yuan if delivery.sales_yuan else None
    level = None
    if revenue_ratio is not None:
        level = 1 + sum((revenue_ratio >= low, revenue_ratio >= middle, revenue_ratio > high))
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
    multiple_years = len({month[:4] for month in month_amounts}) > 1
    plan_rows, plan_copy = [], []
    series = PLAN_AMOUNT_FIELDS
    scale = Decimal(100_000_000)
    for month, (reduction, increase) in sorted(month_amounts.items()):
        plan_rows.append({
            "月份": month if multiple_years else f"{int(month[-2:])}月",
            series[0]: _metric(reduction / scale, "亿元"),
            series[1]: _metric(increase / scale, "亿元"),
        })
    for index, label in enumerate(series):
        total = sum(amounts[index] for amounts in month_amounts.values()) / scale
        rankings = []
        for group_name, group in (("型号", models), ("客户", customers)):
            top = sorted(group.items(), key=lambda pair: (-pair[1][index], pair[0]))[:3]
            if top := [f"{name}（{values[index] / scale:.2f} 亿元）" for name, values in top if values[index] > 0]:
                rankings.append(f"{group_name}：{'、'.join(top)}")
        suffix = "，" + "；".join(rankings) if rankings else ""
        plan_copy.append(f"**本期累计{label}：{total:.2f} 亿元**{suffix}。")
    line = {"slots": {
        "categoryAxis": [_slot("月份", "Dimension")],
        "valueAxis": [_slot(label, "Indicator") for label in series],
    }, "rows": plan_rows}
    detail_rows = [{
        "订单编号": order.order_id, "客户": order.customer, "订单名称": order.name,
        "区域": order.region, "产品部": order.department, "应用领域": order.application,
        "产品类型": order.product_type, "电芯型号": order.model,
        SHIPMENT_POWER_FIELD: _metric(order.planned_mwh / 1000, "GWh"),
        "计划出货时间": order.planned_date.isoformat(),
        "滞留天数": _delay_days(evidence.as_of, order.planned_date), "销售代表": order.salesperson,
    } for order in overdue[:10]]
    fields = [
        "订单编号", "客户", "订单名称", "区域", "产品部", "应用领域", "产品类型", "电芯型号",
        SHIPMENT_POWER_FIELD, "计划出货时间", "滞留天数", "销售代表",
    ]
    table = {"slots": {"tableFields": [
        _slot(label, "Indicator" if label in (SHIPMENT_POWER_FIELD, "滞留天数") else "Dimension")
        for label in fields
    ]}, "rows": detail_rows}
    grade = (
        f"占同期累计销售额 **{delivery.sales_yuan / scale:.2f} 亿元**的 {revenue_ratio:.2f}%，等级 {LEVEL_LABELS[level]}。"
        if level else "缺少有效销售额分母，等级待评估。"
    )
    summary = f"未按计划出货 **{len(overdue)} 笔**，影响确认金额 **{pending / scale:.2f} 亿元**，{grade}"
    if overdue:
        summary += f"最长滞留 {(evidence.as_of - overdue[0].planned_date).days} 天。"
    return [
        (SHIPMENT_CONFIRMATION_CARD, "ai-summary-card", {
            "title": "AI 总结", "content": summary, "datasets": {"table": table},
        }),
        (PLAN_DEVIATION_CARD, "ai-summary-card", {
            "title": "AI 分析", "content": "\n\n".join(plan_copy), "datasets": {"line": line},
        }),
    ]


def _slot(code: str, field_type: str) -> dict:
    return {"identifierCode": code, "label": code, "fieldType": field_type}


def _delay_days(as_of: date, planned: date) -> dict:
    days = (as_of - planned).days
    return {"value": days, "formatValue": str(days)}


def build_publications(
    evidence: ComponentEvidence,
    definitions: WorkbookDefinitions,
    *,
    interpret: Interpreter | None = None,
) -> list[ComponentPublication]:
    publications = []
    if evidence.growth is not None:
        publications.extend(_growth(evidence, definitions, interpret))
    if evidence.delivery is not None:
        publications.extend(_delivery(evidence, definitions))
    rows = [
        ComponentPublication(
            request=ComponentRequest(
                cardId=card_id, filters=evidence.filters, viewpoint=Viewpoint(value=evidence.viewpoint),
            ),
            componentType=kind, data=data,
        )
        for card_id, kind, data in publications
    ]
    if evidence.market_forecast:
        years = [row.year for row in evidence.market_forecast]
        period = evidence.period_filter
        forecast_period = period.model_copy(update={
            "value": [date(min(years), 1, 1).isoformat(), date(max(years), 12, 31).isoformat()],
        })
        filters = [forecast_period if item is period else item for item in evidence.filters]
        rows.append(ComponentPublication(
            request=ComponentRequest(cardId=MARKET_FORECAST_CARD, filters=filters,
                                     viewpoint=Viewpoint(value=evidence.viewpoint)),
            componentType="ai-summary-card", data=build_market_forecast(evidence.market_forecast),
        ))
    if evidence.market_shipments:
        rows.append(ComponentPublication(
            request=ComponentRequest(cardId=MARKET_SHARE_CARD, filters=evidence.filters,
                                     viewpoint=Viewpoint(value=evidence.viewpoint)),
            componentType="ai-summary-card", data=build_market_share(evidence.market_shipments),
        ))
    return rows


def publish_evidence(
    config: PgConfig,
    evidence: ComponentEvidence,
    definitions: WorkbookDefinitions,
    *,
    interpret: Interpreter | None = None,
) -> int:
    return publish_components(
        config, build_publications(evidence, definitions, interpret=interpret),
        dataset="published", published_at=evidence.captured_at,
    )
