"""Business evidence snapshot accepted by the Cockpit card publisher.

The snapshot is prepared by the data side (MAL / controlled SQL) per viewpoint
and period.  All card cards are computed deterministically from these facts;
no field is invented when the corresponding fact is absent.
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator

from .component_results import ComponentFilter


Amount = Annotated[Decimal, Field(ge=0, allow_inf_nan=False)]
MONTH = r"^[0-9]{4}-(0[1-9]|1[0-2])$"
STAGE_CODES = ("acquire", "tech", "quote", "solution", "bid", "contract")
LOST_STAGE_CODES = ("acquire", "tech", "quote", "solution", "bid", "contract", "delivery")
STAGE_LABELS = {
    "acquire": "商机获取",
    "tech": "技术交流",
    "quote": "报价",
    "solution": "方案推动",
    "bid": "投标",
    "contract": "合同签订",
    "delivery": "批量交付",
}


class EvidenceModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


# ---------------------------------------------------------------------------
# HOME-01 growth


Dimension = Literal["market", "customer", "opportunity", "launch"]
GROWTH_DIMENSIONS = {
    "market": "F003", "customer": "F004", "opportunity": "F005", "launch": "F006",
}


class Observation(EvidenceModel):
    id: str = Field(min_length=1)
    dimension: Dimension
    label: str = Field(min_length=1, max_length=96)
    value: Decimal = Field(allow_inf_nan=False)
    unit: str = Field(min_length=1, max_length=20)
    candidate_causes: list[str] = Field(default_factory=list)


class CoverageBreakdownRow(EvidenceModel):
    dimension: Literal["department", "region", "customer", "product"]
    name: str = Field(min_length=1, max_length=128)
    annual_target_gwh: Amount
    opportunity_forecast_gwh: Amount


class LaunchEvidence(EvidenceModel):
    system_gwh: Amount | None = None
    key_product_gwh: Amount | None = None
    new_product_gwh: Amount | None = None
    scope_note: str = ""


class GrowthEvidence(EvidenceModel):
    forecast_gwh: Amount
    annual_target_gwh: Amount
    observations: list[Observation] = Field(default_factory=list)
    coverage_breakdown: list[CoverageBreakdownRow] = Field(default_factory=list)
    launch: LaunchEvidence | None = None


# ---------------------------------------------------------------------------
# HOME-02 conversion


StageCode = Literal["acquire", "tech", "quote", "solution", "bid", "contract"]
LostStageCode = Literal["acquire", "tech", "quote", "solution", "bid", "contract", "delivery"]


class CustomerGwh(EvidenceModel):
    customer: str = Field(min_length=1, max_length=128)
    gwh: Amount


class StageStep(EvidenceModel):
    name: str = Field(min_length=1, max_length=128)
    pending_gwh: Amount
    max_days: int | None = Field(default=None, ge=0)
    count: int | None = Field(default=None, ge=0)


class StepCount(EvidenceModel):
    name: str = Field(min_length=1, max_length=128)
    count: int = Field(ge=0)


class StageStats(EvidenceModel):
    stage: StageCode
    unfinished_count: int | None = Field(default=None, ge=0)
    avg_days: Decimal | None = Field(default=None, ge=0)
    unfinished_gwh: Amount
    overdue_gwh: Amount = Decimal(0)
    severe_gwh: Amount = Decimal(0)
    overdue_count: int = Field(default=0, ge=0)
    severe_count: int = Field(default=0, ge=0)
    max_days: int | None = Field(default=None, ge=0)
    steps: list[StageStep] = Field(default_factory=list)
    top_customers: list[CustomerGwh] = Field(default_factory=list)
    top10_steps: list[StepCount] = Field(default_factory=list)
    # Quote-specific facts (V1.6 row 14 / R027 / R028).
    big_customer_overdue_count: int = Field(default=0, ge=0)
    big_customer_overdue_gwh: Amount = Decimal(0)
    repeat_inquiry_count: int = Field(default=0, ge=0)
    repeat_inquiry_days: str = ""
    reprice_count: int = Field(default=0, ge=0)
    reprice_amount_yuan: Amount = Decimal(0)

    @model_validator(mode="after")
    def check_consistency(self):
        if self.severe_gwh > self.overdue_gwh:
            raise ValueError("严重超期电量不能超过超期电量")
        if self.severe_count > self.overdue_count:
            raise ValueError("严重超期商机数不能超过超期商机数")
        if self.overdue_gwh > self.unfinished_gwh:
            raise ValueError("超期电量不能超过本阶段未完成电量")
        if self.severe_gwh > self.unfinished_gwh:
            raise ValueError("严重超期电量不能超过本阶段未完成电量")
        step_names = [step.name for step in self.steps]
        if len(step_names) != len(set(step_names)):
            raise ValueError("阶段环节名称不能重复")
        customer_names = [row.customer for row in self.top_customers]
        if len(customer_names) != len(set(customer_names)):
            raise ValueError("受影响客户名称不能重复")
        return self


class BidStats(EvidenceModel):
    wins: int = Field(ge=0)
    losses: int = Field(ge=0)
    abandons: int = Field(ge=0)
    win_rate_pct: Decimal | None = None
    win_rate_yoy_pp: Decimal | None = None
    lost_gwh: Amount = Decimal(0)
    abandoned_gwh: Amount = Decimal(0)
    loss_reasons: list[str] = Field(default_factory=list)
    priority_projects: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def check_win_rate(self):
        decided = self.wins + self.losses
        computed = Decimal(self.wins * 100) / decided if decided else None
        if self.win_rate_pct is not None and computed is not None:
            if abs(self.win_rate_pct - computed) > Decimal("0.01"):
                raise ValueError("投标中标率与中标/丢标项目数不一致")
        if self.win_rate_pct is not None and decided == 0:
            raise ValueError("缺少中标/丢标项目数，不能提供中标率")
        return self

    @property
    def computed_win_rate(self) -> Decimal | None:
        decided = self.wins + self.losses
        return Decimal(self.wins * 100) / decided if decided else None


class LostOpportunity(EvidenceModel):
    opportunity_id: str = Field(min_length=1)
    stage: LostStageCode
    gwh: Amount
    customer: str = Field(min_length=1, max_length=128)
    reason: str = Field(min_length=1, max_length=64)
    note: str = ""


class UnsignedOpportunity(EvidenceModel):
    opportunity_id: str = Field(min_length=1)
    customer: str = Field(min_length=1, max_length=128)
    project_name: str = Field(min_length=1, max_length=256)
    gwh: Amount
    days: int | None = Field(default=None, ge=0)
    stage: StageCode | None = None
    product_type: str = ""
    model: str = ""
    department: str = ""
    application: str = ""
    salesperson: str = ""


class ConversionEvidence(EvidenceModel):
    current_avg_days: Decimal | None = Field(default=None, ge=0)
    previous_avg_days: Decimal | None = Field(default=None, ge=0)
    stages: list[StageStats] = Field(min_length=1)
    bids: BidStats | None = None
    lost: list[LostOpportunity] | None = None
    unsigned_top: list[UnsignedOpportunity] | None = None

    @model_validator(mode="after")
    def check_stages(self):
        codes = [row.stage for row in self.stages]
        if len(codes) != len(set(codes)):
            raise ValueError("商机转化阶段不能重复")
        if self.lost is not None:
            ids = [item.opportunity_id for item in self.lost]
            if len(ids) != len(set(ids)):
                raise ValueError("丢单商机须按商机ID去重")
        if self.unsigned_top is not None:
            ids = [item.opportunity_id for item in self.unsigned_top]
            if len(ids) != len(set(ids)):
                raise ValueError("未签商机须按商机ID去重")
        return self


# ---------------------------------------------------------------------------
# Customer list (HOME-01 customer, OPP-02 summaries)


class CustomerOpportunity(EvidenceModel):
    opportunity_id: str = Field(min_length=1)
    name: str = Field(min_length=1, max_length=256)
    product_type: str = ""
    model: str = ""
    sales_center: str = ""
    stage: str = ""
    signed: bool = False
    forecast_mwh: Amount
    forecast_wan_yuan: Amount | None = None
    salesperson: str = ""


class CustomerRow(EvidenceModel):
    customer: str = Field(min_length=1, max_length=128)
    tier: str = Field(min_length=1, max_length=64)
    target_mwh: Amount
    signed_forecast_mwh: Amount = Decimal(0)
    unsigned_forecast_mwh: Amount = Decimal(0)
    ordered_mwh: Amount = Decimal(0)
    salesperson: str = ""
    forecast_complete: bool = True
    opportunities: list[CustomerOpportunity] = Field(default_factory=list)

    @model_validator(mode="after")
    def check_opportunities(self):
        ids = [item.opportunity_id for item in self.opportunities]
        if len(ids) != len(set(ids)):
            raise ValueError(f"客户 {self.customer} 的商机ID重复")
        return self

    @property
    def total_forecast_mwh(self) -> Decimal:
        return self.signed_forecast_mwh + self.unsigned_forecast_mwh

    @property
    def no_forecast(self) -> bool:
        return self.forecast_complete and self.total_forecast_mwh == 0

    @property
    def unsigned_exists(self) -> bool:
        return self.unsigned_forecast_mwh > 0 or any(
            not item.signed and item.forecast_mwh > 0 for item in self.opportunities
        )


# ---------------------------------------------------------------------------
# OPP-01 targets


class TargetValues(EvidenceModel):
    name: str = Field(min_length=1, max_length=128)
    sales_target_yuan: Amount = Decimal(0)
    sales_actual_yuan: Amount | None = None
    sales_forecast_yuan: Amount | None = None
    shipment_target_gwh: Amount | None = None
    shipment_actual_gwh: Amount | None = None
    shipment_forecast_gwh: Amount | None = None


class TargetBreakdown(EvidenceModel):
    dimension: Literal["department", "region", "customer", "product"]
    rows: list[TargetValues] = Field(min_length=1)

    @model_validator(mode="after")
    def check_names(self):
        names = [row.name for row in self.rows]
        if len(names) != len(set(names)):
            raise ValueError("目标达成维度主体不能重复")
        return self


class TargetsEvidence(EvidenceModel):
    overall: TargetValues
    breakdowns: list[TargetBreakdown] = Field(default_factory=list)

    @model_validator(mode="after")
    def check_dimensions(self):
        dimensions = [row.dimension for row in self.breakdowns]
        if len(dimensions) != len(set(dimensions)):
            raise ValueError("目标达成维度不能重复")
        return self


# ---------------------------------------------------------------------------
# ORD-01 orders / ORD-02 shipments


class OrderRow(EvidenceModel):
    month: str = Field(pattern=MONTH)
    model: str = Field(min_length=1, max_length=128)
    customer: str = Field(min_length=1, max_length=128)
    customer_tier: str = ""
    amount_yuan: Amount
    volume_gwh: Annotated[Decimal, Field(gt=0, allow_inf_nan=False)]
    gross_margin_pct: Decimal | None = Field(default=None, allow_inf_nan=False)
    red_zone: bool | None = None

    @model_validator(mode="after")
    def check_red_zone(self):
        if self.gross_margin_pct is None and self.red_zone is None:
            raise ValueError("订单须提供 gross_margin_pct 或 red_zone")
        if self.gross_margin_pct is not None and self.red_zone is not None:
            if self.red_zone != (self.gross_margin_pct < 12):
                raise ValueError("红区标记与审批毛利率<12%口径不一致")
        return self

    @property
    def is_red_zone(self) -> bool:
        if self.red_zone is not None:
            return self.red_zone
        return self.gross_margin_pct is not None and self.gross_margin_pct < 12


class ShipmentRow(EvidenceModel):
    month: str = Field(pattern=MONTH)
    product_type: str = Field(min_length=1, max_length=32)
    customer_tier: str = Field(min_length=1, max_length=64)
    region: str = Field(min_length=1, max_length=64)
    department: str = Field(min_length=1, max_length=128)
    volume_gwh: Amount

    @model_validator(mode="after")
    def check_product_type(self):
        if self.product_type not in ("电芯", "PACK", "系统", "其他"):
            raise ValueError("产品类型须为电芯、PACK（系统）或其他")
        return self


# ---------------------------------------------------------------------------
# DEL-01 coordination, DEL-02 delivery


class CoordinationRow(EvidenceModel):
    month: str = Field(pattern=MONTH)
    customer: str = Field(min_length=1, max_length=128)
    salesperson: str = ""
    department: str = Field(min_length=1, max_length=128)
    sales_forecast_gwh: Amount
    actual_orders_gwh: Amount
    capacity_gwh: Amount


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
    previous_pending_yuan: Amount | None = None
    unshipped_orders: list[UnshippedOrder]
    plan: list[PlanFact]


# ---------------------------------------------------------------------------
# HOME-01 market


class MarketForecastYear(EvidenceModel):
    year: int = Field(ge=1, le=9999)
    by_product_gwh: dict[str, Amount]
    by_region_gwh: dict[str, Amount] = Field(min_length=1)


class MarketShipmentMonth(EvidenceModel):
    month: str = Field(pattern=MONTH)
    global_gwh: Annotated[Decimal, Field(gt=0, allow_inf_nan=False)]
    vendor_gwh: dict[str, Amount] = Field(min_length=3)


class Interpretation(EvidenceModel):
    observation_ids: list[str] = Field(default_factory=list)
    causes: dict[str, list[str]] = Field(default_factory=dict)


class ComponentEvidence(EvidenceModel):
    source_revision: str = Field(min_length=1)
    viewpoint: Literal["总裁视角", "产品部视角"]
    filters: list[ComponentFilter] = Field(min_length=1, max_length=64)
    as_of: date
    captured_at: AwareDatetime
    growth: GrowthEvidence | None = None
    conversion: ConversionEvidence | None = None
    customers: list[CustomerRow] | None = None
    targets: TargetsEvidence | None = None
    orders: list[OrderRow] | None = None
    shipments: list[ShipmentRow] | None = None
    coordination: list[CoordinationRow] | None = None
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

    @property
    def cutoff(self) -> date:
        begin, end = self.period
        return min(end, self.as_of)

    def _validate_months(self, months: set[str], name: str, *, require_all: bool = False) -> None:
        begin, cutoff = self.period[0], self.cutoff
        expected = _months(begin, cutoff)
        if begin.year != cutoff.year:
            raise ValueError(f"{name} 须为单一年度查询")
        unknown = months - expected
        if unknown:
            raise ValueError(f"{name} 月份超出查询期：{'、'.join(sorted(unknown))}")
        if require_all and expected - months:
            raise ValueError(f"{name} 须覆盖查询期内截至观察日的全部月份")

    @model_validator(mode="after")
    def check_scope(self):
        begin, end = self.period
        has_domain = any((
            self.growth, self.conversion, self.customers, self.targets, self.orders,
            self.shipments, self.coordination, self.delivery,
            self.market_shipments, self.market_forecast,
        ))
        if not has_domain:
            raise ValueError("缺少卡片证据")
        dated = any((
            self.growth, self.conversion, self.customers, self.targets, self.orders,
            self.shipments, self.coordination, self.delivery, self.market_shipments,
        ))
        if dated and self.as_of < begin:
            raise ValueError("观察日早于查询期")
        if self.growth is not None:
            ids = [row.id for row in self.growth.observations]
            if len(ids) != len(set(ids)):
                raise ValueError("增长证据 ID 重复")
            dims = [(row.dimension, row.name) for row in self.growth.coverage_breakdown]
            if len(dims) != len(set(dims)):
                raise ValueError("商机覆盖拆解维度不能被重复行覆盖")
            if any(row.opportunity_forecast_gwh < 0 for row in self.growth.coverage_breakdown):
                raise ValueError("商机覆盖拆解预测电量不能为负")
        if self.conversion is not None:
            ids = [item.opportunity_id for item in (self.conversion.lost or [])]
            if len(ids) != len(set(ids)):
                raise ValueError("丢单商机须按商机ID去重")
        if self.customers is not None:
            names = [row.customer for row in self.customers]
            if len(names) != len(set(names)):
                raise ValueError("客户清单不能重复")
        if self.orders is not None:
            self._validate_months({row.month for row in self.orders}, "订单价格证据")
        if self.shipments is not None:
            self._validate_months({row.month for row in self.shipments}, "发货结构证据")
        if self.coordination is not None:
            self._validate_months(
                {row.month for row in self.coordination}, "产销协同证据", require_all=True,
            )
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
            self._validate_months({row.month for row in plans}, "计划偏差证据")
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
        if row.by_product_gwh.keys() != set(("大储", "小储", "其他")):
            raise ValueError("各年须提供完整产品类型及相同区域范围")
        if row.by_region_gwh.keys() != regions:
            raise ValueError("各年须提供完整产品类型及相同区域范围")
        difference = abs(sum(row.by_product_gwh.values()) - sum(row.by_region_gwh.values()))
        rounding = Decimal("0.005") * (len(("大储", "小储", "其他")) + len(regions))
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
