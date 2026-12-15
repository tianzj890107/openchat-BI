"""Compute Cockpit card facts from a dated business evidence snapshot.

All numeric facts, trigger conditions and L1-L4 levels are deterministic and
traceable to the four EVE workbooks (two V1.6 requirement books and two
ontology books).  Both 总裁视角 and 产品部视角 share this pipeline; viewpoint
differences are limited to the dimensions, labels and tier sets defined by the
matching requirement book.
"""
from __future__ import annotations

from datetime import date

from ..web.conversation_pg import PgConfig
from .component_contract import (
    ANALYSIS_CARD_ID, LEGACY_ANALYSIS_NODES, MARKET_FORECAST_CARD,
)
from .component_conversion import build_conversion
from .component_customers import build_customer_summaries
from .component_delivery import build_delivery
from .component_evidence import ComponentEvidence, Interpretation, Observation
from .component_growth import build_growth
from .component_orders import build_orders
from .component_overview import build_overview
from .component_results import (
    ComponentFilter, ComponentNode, ComponentPublication, ComponentRequest,
    Viewpoint, publish_components,
)
from .component_workbooks import WorkbookDefinitions

__all__ = [
    "ComponentEvidence", "Interpretation", "Observation", "build_publications",
    "publish_evidence", "publish_components",
]


def _request(
    evidence: ComponentEvidence,
    card_id: str,
    *,
    node_id: str | None = None,
) -> ComponentRequest:
    filters = evidence.filters
    if card_id == MARKET_FORECAST_CARD and evidence.market_forecast:
        years = [row.year for row in evidence.market_forecast]
        period = evidence.period_filter
        forecast_period = period.model_copy(update={
            "value": [
                date(min(years), 1, 1).isoformat(),
                date(max(years), 12, 31).isoformat(),
            ],
        })
        filters = [forecast_period if item is period else item for item in evidence.filters]
    node = None
    if node_id is not None:
        node_name = next(
            (name for alias, (item_id, name) in LEGACY_ANALYSIS_NODES.items() if item_id == node_id),
            None,
        )
        node = ComponentNode(nodeId=node_id, nodeName=node_name)
    return ComponentRequest(
        cardId=card_id,
        filters=filters,
        viewpoint=Viewpoint(value=evidence.viewpoint),
        **({"node": node} if node is not None else {}),
    )


def build_publications(
    evidence: ComponentEvidence,
    definitions: WorkbookDefinitions,
    *,
    interpret=None,
) -> list[ComponentPublication]:
    entries: list[tuple[str, str, dict, str | None]] = []

    growth_publications, growth_results = build_growth(
        evidence, definitions, interpret=interpret,
    )
    entries.extend(growth_publications)

    if evidence.conversion is not None:
        conversion_publications, conversion_result = build_conversion(evidence, definitions)
        entries.extend(conversion_publications)
    else:
        conversion_result = {}

    if evidence.orders or evidence.shipments:
        order_publications, order_results = build_orders(evidence, definitions)
        entries.extend(order_publications)
    else:
        order_results = {}

    if evidence.coordination or evidence.delivery:
        delivery_publications, delivery_results = build_delivery(evidence, definitions)
        entries.extend(delivery_publications)
    else:
        delivery_results = {}

    if evidence.customers is not None:
        for card_id, kind, data in build_customer_summaries(
            evidence.customers, evidence.viewpoint,
        ):
            entries.append((card_id, kind, data, None))

    results = {
        "growth": growth_results.get("growth"),
        "market": growth_results.get("market"),
        "conversion": conversion_result or None,
        "price": order_results.get("price"),
        "price_item": order_results.get("price_item"),
        "structure": order_results.get("structure"),
        "structure_item": order_results.get("structure_item"),
        "coordination": delivery_results.get("coordination"),
        "delivery": delivery_results.get("delivery"),
    }
    entries.extend(build_overview(evidence, definitions, results))

    publications: list[ComponentPublication] = []
    seen: set[tuple] = set()
    for card_id, kind, data, node_id in entries:
        identity = (card_id, node_id)
        if identity in seen:
            raise ValueError(f"同一批次生成了重复的卡片范围：{card_id}")
        seen.add(identity)
        publications.append(ComponentPublication(
            request=_request(evidence, card_id, node_id=node_id),
            componentType=kind,
            data=data,
        ))
    return publications


def publish_evidence(
    config: PgConfig,
    evidence: ComponentEvidence,
    definitions: WorkbookDefinitions,
    *,
    interpret=None,
) -> int:
    return publish_components(
        config, build_publications(evidence, definitions, interpret=interpret),
        dataset="published", published_at=evidence.captured_at,
    )
