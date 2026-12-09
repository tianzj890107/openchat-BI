"""Published Cockpit component results in the conversation PostgreSQL database."""
from __future__ import annotations

import logging
import os
from datetime import date, datetime, timezone
from typing import Annotated, Literal

from fastapi import APIRouter
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute
from pydantic import BaseModel, ConfigDict, Field, JsonValue, StringConstraints, model_validator

from ..web import conversation_pg
from .publications import digest

logger = logging.getLogger(__name__)
TABLE = "bi_agent_cockpit_component_results"
ComponentType = Literal[
    "ai-risk-cards", "ai-summary-card", "ai-risk-insight-cards", "ai-risk-analysis-cards"
]
Dataset = Literal["prototype", "published"]
Identifier = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=256)]


class Placement(BaseModel):
    containerId: Identifier
    kind: Identifier
    templateId: Identifier
    tabId: Identifier | None = None


class FilterOperator(BaseModel):
    model_config = ConfigDict(extra="forbid")
    code: Identifier
    type: Identifier


class ComponentFilter(BaseModel):
    model_config = ConfigDict(extra="forbid")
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
    componentType: ComponentType
    componentId: Identifier
    embedPath: list[Placement] = Field(max_length=16)
    filters: list[ComponentFilter] = Field(max_length=64)
    viewpoint: Viewpoint
    node: ComponentNode | None = None
    description: str | None = None

    @model_validator(mode="after")
    def require_analysis_node(self):
        if self.componentType == "ai-risk-analysis-cards" and self.node is None:
            raise ValueError("风险分析卡必须传 node.nodeId")
        return self

    def scope_key(self) -> str:
        return digest({
            "cardId": self.cardId,
            "componentType": self.componentType,
            "componentId": self.componentId,
            "embedPath": [item.model_dump(exclude_none=True) for item in self.embedPath],
            "filters": sorted(digest(item.model_dump(mode="json")) for item in self.filters),
            "viewpoint": self.viewpoint.value,
            "nodeId": self.node.nodeId if self.node else None,
        })


class ComponentResponse(BaseModel):
    success: bool
    code: int
    message: str
    data: dict[str, JsonValue] | None


class ComponentPublication(BaseModel):
    request: ComponentRequest
    data: dict[str, JsonValue]
    code: Literal[0, 200] = 200

    @model_validator(mode="after")
    def validate_component_data(self):
        if self.request.componentType == "ai-summary-card":
            if not isinstance(self.data.get("content"), str):
                raise ValueError("总结卡须包含字符串 content")
        elif not isinstance(self.data.get("items"), list):
            raise ValueError("卡片组须包含 items 数组")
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

    scopes = [publication.request.scope_key() for publication in publications]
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
            (dataset, scope, Jsonb(publication.request.model_dump(mode="json", exclude_none=True)),
             Jsonb(publication.data), publication.code, timestamp)
            for scope, publication in zip(scopes, publications)
        ])
        return cur.rowcount


def read_component(config: conversation_pg.PgConfig, request: ComponentRequest, dataset: Dataset):
    from psycopg import sql

    with conversation_pg._connect(config) as conn, conn.cursor() as cur:
        conn.read_only = True
        cur.execute(sql.SQL("SELECT code, data FROM {} WHERE dataset = %s AND scope_key = %s").format(
            _table(config)), (dataset, request.scope_key()))
        return cur.fetchone()


def _failure(code: int, message: str) -> JSONResponse:
    response = ComponentResponse(success=False, code=code, message=message, data=None)
    return JSONResponse(status_code=code, content=response.model_dump())


class ComponentRoute(APIRoute):
    def get_route_handler(self):
        handle = super().get_route_handler()

        async def route(request):
            try:
                return await handle(request)
            except RequestValidationError as exc:
                error = exc.errors()[0]
                field = ".".join(str(part) for part in error["loc"][1:])
                return _failure(422, f"入参错误 {field or 'body'} · {error['msg']}")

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
    from psycopg import Error

    dataset = os.getenv("COCKPIT_COMPONENT_DATASET", "").strip()
    if dataset not in ("prototype", "published"):
        return _failure(503, "当前环境未启用卡片结果读取")
    config = conversation_pg.config()
    if config is None:
        return _failure(503, "卡片结果库未配置")
    try:
        row = read_component(config, request, dataset)
    except Error as exc:
        logger.warning("Cockpit component read failed (%s)", type(exc).__name__)
        return _failure(503, "卡片结果库暂不可用")
    if row is None:
        return _failure(404, "当前组件及筛选范围暂无已发布结果")
    code, data = row
    return ComponentResponse(success=True, code=code, message="ok", data=data)
