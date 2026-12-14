"""Bind the shared analysis tools to a versioned, registered ontology source."""
from __future__ import annotations

import json

from ..analysis360 import ontology
from ..analysis360.source import RegisteredAnalysisSource
from ..concurrency import get_doris_limiter
from ..reliability import Provenance, normalize_query_result
from . import _limited_executor


def _items(config, text):
    exact = ontology.element_kind(config, text)
    if exact in ontology.ELEMENT_TYPES:
        return [(exact, text)]
    return [(hit["kind"], hit["code"]) for hit in ontology.match_by_name(config, text, ontology.ELEMENT_TYPES)]


def _hit(config, kind, code):
    label = " ".join(str(config[kind][code].get("name") or code).split())
    return f"[{code}] {label} ({ontology.ELEMENT_TYPES[kind]})"


def _json(value):
    return json.dumps(value, ensure_ascii=False, default=str)


def _data_result(source, result):
    status = result["status"]
    if status not in {"ok", "zero", "empty", "missing", "incomplete"}:
        return "Error: " + _json(result)
    index = result.get("queryIndex") or result.get("relation", "")
    metric_codes = source.config["queries"].get(index, {}).get("metrics", [])
    names = {code: source.config["metrics"][code]["name"] for code in metric_codes if code in source.config["metrics"]}
    evidence = source.evidence.get(result.get("evidenceId"), {})
    envelope = normalize_query_result(
        {"columns": result["columns"], "rows": result["rows"]},
        scope={**source.scope_ref(), "filters": result.get("parameters", {})},
        semantic={
            "metric_codes": metric_codes, "metric_names": names,
            "evidence_id": result.get("evidenceId"), "quality": status,
            "available": status in {"ok", "zero"}, "truncated": result.get("truncated", False),
        },
        provenance=Provenance(source=source.config["ontology"], query_id=index, timestamp=evidence.get("dataAsOf", "")),
    )
    details = {key: value for key, value in result.items() if key not in {"columns", "rows"}}
    return _json({**details, **envelope.to_dict()})


def build_registered_executors(source: RegisteredAnalysisSource):
    config = source.config

    def semantic(params, cwd):
        text = str(params.get("query") or "").strip()
        hits = _items(config, text)[:min(20, max(1, int(params.get("limit") or 10)))]
        entries = [_hit(config, kind, code) for kind, code in hits]
        requested = params.get("analysis_scope")
        if requested is not None:
            if not isinstance(requested, dict):
                return "Error: analysis_scope 必须是对象。"
            scope = {**requested, "question": text}
            # A text match is a candidate. An exact ontology code or the
            # user's confirmed choice can be an explicit scope anchor.
            if ontology.element_kind(config, text.upper()) in {"metrics", "risks", "causes"} and not scope.get("anchor_codes"):
                scope["anchor_codes"] = [text.upper()]
            entries.append("分析范围 " + _json(source.resolve_scope(scope)))
        return "\n".join(entries) if entries else "当前本体未匹配到明确元素，请确认指标或风险名称。"

    def term(params, cwd):
        text = str(params.get("term") or "").strip()
        hits = _items(config, text)[:5]
        return "\n".join(_hit(config, kind, code) for kind, code in hits) or "当前储能本体未匹配到此术语。"

    def describe(name, text, kinds):
        hits = [(kind, code) for kind, code in _items(config, text) if kind in kinds]
        if not hits:
            return f"{name}: 当前储能本体未匹配到此编码或名称。"
        if len(hits) != 1:
            return "请先确认本体编码：\n" + "\n".join(_hit(config, kind, code) for kind, code in hits[:5])
        kind, code = hits[0]
        definition = config[kind][code]
        graph = ontology.visual_subgraph(config, code, "context")
        lines = [_hit(config, kind, code)]
        lines.extend(_hit(config, ontology.element_kind(config, item["code"]), item["code"]) for item in graph["nodes"][1:])
        if kind in {"risks", "causes", "metrics"}:
            context = source.get_subgraph({"code": code})
            lines.append(_json({"definition": context["subgraph"], "queries": context["queries"]}))
        else:
            lines.append(_json({key: value for key, value in definition.items() if key != "table"}))
        if graph["links"]:
            lines.append(f"关系证据 ({len(graph['links'])})\n" + _json(graph["links"]))
        return "\n".join(lines)

    def describe_entity(params, cwd):
        return describe("Ontology-EntityDescribe", str(params.get("entity") or "").strip(), ontology.ELEMENT_TYPES)

    def metric(params, cwd):
        return describe("MetricCalculation", str(params.get("metric") or "").strip(), {"metrics"})

    def metric_query(params, cwd):
        index = str(params.get("query_index") or "").strip()
        parameters = params.get("query_parameters", {})
        if not isinstance(parameters, dict):
            return "Error: query_parameters 必须是对象。"
        if any(params.get(field) for field in ("sql", "table", "filters", "sorts")):
            return "Error: 储能指标查询请使用登记的 query_index 和 query_parameters。"
        if not index:
            indexes = ontology.queries_for_metrics(config, params.get("metric_codes") or [])
            choices = [ontology.query_card(config, key) for key in indexes if key in source.allowed][:15]
            return "Error: 请按已确认范围和维度选择一个登记查询。候选：" + _json(choices)
        query = config["queries"].get(index)
        if query:
            codes = set(params.get("metric_codes") or [])
            available = set(query["metrics"]) | {item["code"] for item in query["outputs"] if item["role"] == "指标输出"}
            if codes - available:
                return "Error: 所请求的指标不在此登记查询的输出中。"
            card = ontology.query_card(config, index)
            dimensions = {item["code"] for item in card["returnedDimensions"]}
            if set(params.get("dimensions") or []) - dimensions:
                return "Error: 所请求的维度未登记为此查询的返回维度。"
        return _data_result(source, source.execute_query({"query_index": index, "params": parameters}))

    def fact_query(params, cwd):
        relation = params.get("relation")
        if params.get("sql") or params.get("table") or not isinstance(relation, dict):
            return "Error: 储能明细仅支持使用 relation、已登记关系与当前范围的证据。"
        return _data_result(source, source.drill_relation(relation))

    return {
        "Ontology-SemanticQuery": semantic,
        "Ontology-TermDisambiguate": term,
        "MetricCalculation": metric,
        "Ontology-EntityDescribe": describe_entity,
        "Ontology-RelationQuery": describe_entity,
        "Ontology-MetricQuery": _limited_executor(metric_query, get_doris_limiter()),
        "Ontology-FactQuery": _limited_executor(fact_query, get_doris_limiter()),
    }
