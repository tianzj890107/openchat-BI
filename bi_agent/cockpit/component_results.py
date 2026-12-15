"""Published Cockpit component results in the conversation PostgreSQL database."""
from __future__ import annotations

import json
import logging
from dataclasses import is_dataclass, replace
from datetime import date, datetime, timezone
from typing import Annotated, Literal

from fastapi import APIRouter
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute
from pydantic import BaseModel, ConfigDict, Field, JsonValue, StringConstraints, model_validator

from ..web import conversation_pg
from .component_contract import (
    ANALYSIS_CARD_ID,
    ANALYSIS_STORAGE_IDS,
    LEGACY_ANALYSIS_NODES,
    MARKET_DATASETS,
    MARKET_FORECAST_CARD,
    PLAN_DEVIATION_CARD,
    RENAMED_CARD_STORAGE_IDS,
    adapt_component_data,
    is_amount_plan,
    market_contract_problem,
)
from .publications import digest

logger = logging.getLogger(__name__)
TABLE = "bi_agent_cockpit_component_results"
ComponentType = Literal[
    "ai-risk-cards", "ai-summary-card", "ai-risk-insight-cards", "ai-risk-analysis-cards", "table"
]
Dataset = Literal["prototype", "published"]
# Formal card reads use the nightly-published results. Prototype samples stay
# isolated in the `prototype` dataset and are only used by explicit fixtures.
READ_DATASET: Dataset = "published"
Identifier = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=256)]


# Unified business codes. HTTP status describes the transport; the business
# `code` is the contract the frontend switches on. 200 = ok; a query that returns
# no published result is a successful empty answer (200 + 10003), never a 404.
BUSINESS_CODES = {
    "OK": 200,
    "INVALID_PARAM": 10001,
    "FORBIDDEN": 10002,
    "NO_RESULT": 10003,
    "DATASET_DISABLED": 10005,
    "STORAGE_UNAVAILABLE": 10006,
    "INTERNAL": 10007,
}


def _filter_identity(item: ComponentFilter) -> dict:
    payload = item.model_dump(mode="json")
    payload.pop("alias", None)
    code = payload.get("identifierCode")
    if code in IDENTIFIER_ALIASES:
        payload["identifierCode"] = IDENTIFIER_ALIASES[code]
    return payload


def business_code(name: str) -> int:
    return BUSINESS_CODES[name]


class FilterOperator(BaseModel):
    model_config = ConfigDict(extra="forbid")
    code: Identifier
    type: Identifier


# PDT sends its own dimension code ("time") and a display alias; both are
# normalised here so one published row serves the page and direct callers.
IDENTIFIER_ALIASES = {"time": "YWLN_D044"}


class ComponentFilter(BaseModel):
    # `alias` is display metadata from the page; unknown extras are ignored so a
    # harmless label never turns a read into a 422.
    model_config = ConfigDict(extra="ignore")
    alias: str | None = None
    identifierCode: Identifier
    operator: FilterOperator
    value: JsonValue
    valueType: Identifier

    @model_validator(mode="after")
    def validate_date_range(self):
        if self.operator.code == "BETWEEN" and self.operator.type == "DATE" and self.valueType == "ABSOLUTE":
            values = self.value
            if not isinstance(values, list) or len(values) != 2 or not all(isinstance(value, str) for value in values):
                raise ValueError("日期区间须包含开始日和结束日")
            begin, end = (date.fromisoformat(value) for value in values)
            if [begin.isoformat(), end.isoformat()] != values or end < begin:
                raise ValueError("日期区间须按 YYYY-MM-DD 格式从早到晚排列")
        return self


class Viewpoint(BaseModel):
    value: Identifier
    label: str | None = None


class ComponentNode(BaseModel):
    nodeId: Identifier
    nodeName: str | None = None


class ComponentRequest(BaseModel):
    cardId: Identifier = Field(description="卡片业务 ID，由前端查询和后端发布共用")
    filters: list[ComponentFilter] = Field(max_length=64)
    viewpoint: Viewpoint
    node: ComponentNode | None = None

    @model_validator(mode="before")
    @classmethod
    def ignore_nodes_for_other_cards(cls, value):
        if isinstance(value, dict) and str(value.get("cardId", "")).strip() != ANALYSIS_CARD_ID and "node" in value:
            return {key: item for key, item in value.items() if key != "node"}
        return value

    @model_validator(mode="after")
    def require_analysis_node(self):
        if self.cardId == ANALYSIS_CARD_ID and (self.node is None or self.node.nodeId not in ANALYSIS_STORAGE_IDS):
            raise ValueError("商机/订单/交付风险分析须提供有效的 node.nodeId")
        return self

    def storage_card_id(self) -> str:
        # The node has the same storage identity as its previous independent card.
        # Old annual and empty-filter rows can be read without rewriting the table.
        if self.node:
            return ANALYSIS_STORAGE_IDS[self.node.nodeId]
        return RENAMED_CARD_STORAGE_IDS.get(self.cardId, self.cardId)

    def scope_key(self) -> str:
        return digest({
            "cardId": self.storage_card_id(),
            "filters": sorted(digest(_filter_identity(item)) for item in self.filters),
            "viewpoint": self.viewpoint.value,
        })


class ComponentResponse(BaseModel):
    success: bool
    code: int
    message: str
    data: dict[str, JsonValue] | None


class ComponentPublication(BaseModel):
    request: ComponentRequest
    componentType: ComponentType
    data: dict[str, JsonValue]

    @model_validator(mode="after")
    def validate_component_data(self):
        if self.componentType == "ai-summary-card":
            if not isinstance(self.data.get("content"), str):
                raise ValueError("总结卡须包含字符串 content")
        elif self.componentType == "table":
            slots = self.data.get("slots")
            if not isinstance(slots, dict) or not isinstance(slots.get("tableFields"), list):
                raise ValueError("明细表须包含 slots.tableFields 数组")
            if not isinstance(self.data.get("rows"), list):
                raise ValueError("明细表须包含 rows 数组")
        elif not isinstance(self.data.get("items"), list):
            raise ValueError("卡片组须包含 items 数组")
        if self.request.cardId == PLAN_DEVIATION_CARD and not is_amount_plan(self.data):
            raise ValueError("计划偏差须包含计划内减量与计划外增量两条金额序列")
        if self.request.cardId in MARKET_DATASETS:
            if problem := market_contract_problem(self.request.cardId, self.data):
                raise ValueError(problem)
        self.data = adapt_component_data(self.request.cardId, self.data)
        return self


def _table(config: conversation_pg.PgConfig):
    from psycopg import sql

    return sql.Identifier(config.schema, TABLE)


def publish_components(
    config: conversation_pg.PgConfig,
    publications: list[ComponentPublication],
    *,
    dataset: Dataset = "published",
    published_at: datetime | None = None,
) -> int:
    """Validate and publish a batch atomically. Older batches cannot replace newer rows."""
    from psycopg import sql
    from psycopg.types.json import Jsonb

    requests = [_normalise_request(publication.request) for publication in publications]
    scopes = [request.scope_key() for request in requests]
    if len(scopes) != len(set(scopes)):
        raise ValueError("同一批次存在重复组件范围")
    if not publications:
        return 0
    timestamp = published_at or datetime.now(timezone.utc)
    if timestamp.utcoffset() is None:
        raise ValueError("发布时间必须包含时区")

    table = _table(config)
    with conversation_pg._connect(config) as conn, conn.cursor() as cur:
        cur.execute(sql.SQL("""
            CREATE TABLE IF NOT EXISTS {} (
                dataset text NOT NULL CHECK (dataset IN ('prototype', 'published')),
                scope_key text NOT NULL,
                request jsonb NOT NULL,
                data jsonb NOT NULL,
                code integer NOT NULL CHECK (code IN (0, 200)),
                published_at timestamptz NOT NULL,
                PRIMARY KEY (dataset, scope_key)
            )
        """).format(table))
        cur.executemany(sql.SQL("""
            INSERT INTO {} AS stored (dataset, scope_key, request, data, code, published_at)
            VALUES (%s, %s, %s, %s, %s, %s)
            ON CONFLICT (dataset, scope_key) DO UPDATE SET
                request = EXCLUDED.request, data = EXCLUDED.data, code = EXCLUDED.code,
                published_at = EXCLUDED.published_at
            WHERE stored.published_at < EXCLUDED.published_at
        """).format(table), [
            (dataset, scope, Jsonb(request.model_dump(mode="json", exclude_none=True)),
             Jsonb(publication.data), 200, timestamp)
            for scope, request, publication in zip(scopes, requests, publications)
        ])
        return cur.rowcount


def _viewpoint_name(value, label):
    """The page sends the org id as ``value`` and the view name as ``label``.

    Only a numeric value with a non-empty label is treated as an org id; other
    callers keep sending the view name directly and are unaffected.
    """
    value = str(value or "").strip()
    label = str(label or "").strip()
    return label if value.isdigit() and label else value


def _normalise_request(request: "ComponentRequest") -> "ComponentRequest":
    name = _viewpoint_name(request.viewpoint.value, request.viewpoint.label)
    update = {}
    if name != request.viewpoint.value:
        update["viewpoint"] = request.viewpoint.model_copy(update={"value": name})
    if request.cardId in LEGACY_ANALYSIS_NODES:
        node_id, node_name = LEGACY_ANALYSIS_NODES[request.cardId]
        update.update(cardId=ANALYSIS_CARD_ID, node=ComponentNode(nodeId=node_id, nodeName=node_name))
    return request.model_copy(update=update) if update else request


def _request_with_published_filters(request: "ComponentRequest", stored_requests):
    """Reuse the single published filter set when the caller omits filters.

    Empty filters are a different scope key, so a page that sends ``filters: []``
    would never match. If every stored row for this card/viewpoint shares exactly
    one filter set, that set is the only safe interpretation; ambiguity returns
    None and the caller keeps the 404.
    """
    variants = {}
    for stored in stored_requests:
        filters = stored.get("filters") if isinstance(stored, dict) else None
        key = json.dumps(filters, sort_keys=True, ensure_ascii=False)
        variants.setdefault(key, filters)
    if len(variants) != 1:
        return None
    filters = next(iter(variants.values()))
    if not filters:
        return None
    parsed = [ComponentFilter.model_validate(item) for item in filters]
    return request.model_copy(update={"filters": parsed})


def _non_date_filter_key(filters: list[ComponentFilter]) -> list[str]:
    return sorted(
        digest(_filter_identity(item))
        for item in filters
        if not (
            item.operator.code == "BETWEEN"
            and item.operator.type == "DATE"
            and item.valueType == "ABSOLUTE"
        )
    )


def _select_market_forecast_row(
    request: "ComponentRequest",
    stored_rows: list[tuple[dict, dict]],
) -> dict | None:
    """Forecast cards are year-series: ignore the dashboard year filter when the
    publisher stored the forecast under its own multi-year date span."""
    target = _non_date_filter_key(request.filters)
    for stored_request, data in stored_rows:
        try:
            stored = _normalise_request(ComponentRequest.model_validate(stored_request))
        except Exception:
            continue
        if stored.cardId != request.cardId or stored.viewpoint.value != request.viewpoint.value:
            continue
        if _non_date_filter_key(stored.filters) == target:
            return data
    return None


def read_component(config: conversation_pg.PgConfig, request: ComponentRequest, dataset: Dataset):
    from psycopg import sql

    with conversation_pg._connect(config) as conn, conn.cursor() as cur:
        conn.read_only = True
        table = _table(config)
        request = _normalise_request(request)
        scope = request.scope_key()
        stored_identity = (
            dataset, request.viewpoint.value, request.storage_card_id(),
            request.cardId, request.node.nodeId if request.node else None,
        )
        identity_filter = sql.SQL("""
            dataset = %s AND request->'viewpoint'->>'value' = %s AND (
                request->>'cardId' = %s OR
                (request->>'cardId' = %s AND request->'node'->>'nodeId' IS NOT DISTINCT FROM %s)
            )
        """)
        cur.execute(sql.SQL("SELECT data FROM {} WHERE dataset = %s AND scope_key = %s").format(
            table), (dataset, scope))
        row = cur.fetchone()
        if row is not None:
            return _requested_data(request, row[0])

        if not request.filters:
            # The page omits filters; fall back only when the published set is
            # unambiguous for this card and viewpoint.
            cur.execute(sql.SQL("SELECT request FROM {} WHERE {}").format(table, identity_filter), stored_identity)
            retry = _request_with_published_filters(request, [row[0] for row in cur.fetchall()])
            if retry is not None:
                cur.execute(sql.SQL("SELECT data FROM {} WHERE dataset = %s AND scope_key = %s").format(
                    table), (dataset, retry.scope_key()))
                row = cur.fetchone()
                if row is not None:
                    return _requested_data(request, row[0])
                request, scope = retry, retry.scope_key()

        # The dashboard sends its selected calendar year for every card, while
        # market-region-growth is published with the forecast year span
        # (e.g. 2026-2030). Match it by its non-date filters instead of
        # returning an empty 10003.
        if request.cardId == MARKET_FORECAST_CARD:
            cur.execute(sql.SQL("""
                SELECT request, data FROM {}
                WHERE dataset = %s AND request->>'cardId' = %s
                  AND request->'viewpoint'->>'value' = %s
                ORDER BY published_at DESC, scope_key
            """).format(table), (dataset, request.cardId, request.viewpoint.value))
            data = _select_market_forecast_row(request, [(item[0], item[1]) for item in cur.fetchall()])
            if data is not None:
                return _requested_data(request, data)

        # Earlier releases included placement in the key. Saved results still
        # carry the card ID and business scope needed to read them safely.
        cur.execute(sql.SQL("""
            SELECT request, data FROM {}
            WHERE {} AND request ? 'componentId'
            ORDER BY published_at DESC, scope_key
        """).format(table, identity_filter), stored_identity)
        for stored_request, data in cur:
            if ComponentRequest.model_validate(stored_request).scope_key() == scope:
                return _requested_data(request, data)
        return None


def _requested_data(request: ComponentRequest, data: dict):
    if request.cardId == PLAN_DEVIATION_CARD and not is_amount_plan(data):
        return None
    return adapt_component_data(request.cardId, data)


def _failure(name: str, message: str, http_status: int) -> JSONResponse:
    response = ComponentResponse(success=False, code=business_code(name), message=message, data=None)
    return JSONResponse(status_code=http_status, content=response.model_dump())


class ComponentRoute(APIRoute):
    def get_route_handler(self):
        handle = super().get_route_handler()

        async def route(request):
            try:
                return await handle(request)
            except RequestValidationError as exc:
                error = exc.errors()[0]
                field = ".".join(str(part) for part in error["loc"][1:])
                return _failure("INVALID_PARAM", f"入参错误 {field or 'body'} · {error['msg']}", 422)

        return route


router = APIRouter(route_class=ComponentRoute)


@router.post(
    "/ai-components/query",
    response_model=ComponentResponse,
    responses={
        404: {"model": ComponentResponse},
        422: {"model": ComponentResponse},
        503: {"model": ComponentResponse},
    },
)
def query_component(request: ComponentRequest):
    from psycopg import Error, InterfaceError, OperationalError

    # Card results share the conversation database. A customer delivery has no
    # pdt-dev marker, so config() is None there; reading cards must still work
    # without an environment change.
    config = conversation_pg.config() or conversation_pg.builtin_config()
    if config is None:
        return _failure("DATASET_DISABLED", "卡片结果库未配置", 503)
    # A dashboard page opens several card requests together. The mirror default
    # of 3 seconds occasionally expires while pdt-dev bursts fresh PG
    # connections (observed as a 3.17s OperationalError -> 503/10006), even
    # though the database itself is healthy. Give card reads a longer connect
    # budget and one retry for transient connection errors.
    read_config = (
        replace(config, connect_timeout=max(config.connect_timeout, 10))
        if is_dataclass(config) else config
    )
    data = None
    for attempt in range(2):
        try:
            data = read_component(read_config, request, READ_DATASET)
            break
        except Error as exc:
            logger.warning(
                "Cockpit component read failed (attempt %s/2, %s)",
                attempt + 1, type(exc).__name__,
            )
            if attempt == 0 and isinstance(exc, (OperationalError, InterfaceError)):
                continue
            return _failure("STORAGE_UNAVAILABLE", "卡片结果库暂不可用", 503)
    if data is None:
        return _failure("NO_RESULT", "当前组件及筛选范围暂无已发布结果", 200)
    return ComponentResponse(success=True, code=business_code("OK"), message="ok", data=data)
