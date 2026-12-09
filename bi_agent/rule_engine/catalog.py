"""Read-only ontology catalogs: the 业务规则 page and the Agent's context.

Built by ``scripts/build_rule_engine_catalog.py``; the engine never edits a
rule's ontology attributes, only its execution script and output template.
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

ASSETS = Path(__file__).resolve().parent / "assets" / "ontologies"
VERSION = "rule-engine-catalog-1"
# Agent context: sheets in reading order, a cell limit and an overall budget.
CONTEXT_ORDER = ("说明", "业务规则", "指标", "风险", "问题", "根因", "行动建议", "指标-风险-根因-行动建议链路",
                 "指标-问题-根因-行动建议链路", "流程活动", "证据与复检", "维度", "维度派生规则", "业务对象",
                 "逻辑实体", "逻辑实体映射", "对象关系", "实体关系", "接入与范围", "查询注册")
CONTEXT_SKIP_COLUMNS = ("看板", "核对", "变更", "v2.1", "物理", "来源业务属性", "来源逻辑实体", "来源业务对象",
                        "调用", "专家来源", "依据", "术语规范", "英文", "映射方式", "CRM实体", "LTC环节", "是否主",
                        "数据类别", "时间维度", "聚合类型")
CELL_LIMIT = 220
CONTEXT_BUDGET = 90_000


class CatalogUnavailable(RuntimeError):
    pass


@lru_cache(maxsize=1)
def index():
    path = ASSETS / "index.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise CatalogUnavailable(f"规则引擎本体目录不可用：{type(exc).__name__}") from exc
    if data.get("version") != VERSION:
        raise CatalogUnavailable("规则引擎本体目录版本不匹配，请重新运行 scripts/build_rule_engine_catalog.py")
    return data["ontologies"]


def ontology_ids():
    return [item["id"] for item in index()]


@lru_cache(maxsize=8)
def load(ontology_id: str) -> dict:
    entry = next((item for item in index() if item["id"] == ontology_id), None)
    if entry is None:
        raise CatalogUnavailable(f"未知本体：{ontology_id}")
    try:
        data = json.loads((ASSETS / entry["file"]).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise CatalogUnavailable(f"本体 {ontology_id} 的规则目录不可用：{type(exc).__name__}") from exc
    data["byCode"] = {rule["code"]: rule for rule in data["rules"]}
    return data


def rule(ontology_id: str, code: str) -> dict | None:
    return load(ontology_id)["byCode"].get(code)


def rule_name(ontology_id: str, code: str) -> str:
    item = rule(ontology_id, code) or {}
    return (item.get("fields") or {}).get("规则名称", "")


def sheet(ontology_id: str, name: str) -> dict | None:
    data = load(ontology_id)
    if name == "业务规则":
        return dict(sheet=name, columns=data["ruleColumns"], rows=[rule["fields"] for rule in data["rules"]])
    return next((item for item in data["context"] if item["sheet"] == name), None)


def sheet_names(ontology_id: str) -> list[str]:
    data = load(ontology_id)
    return ["业务规则"] + [item["sheet"] for item in data["context"]]


def _table(item, *, cell_limit=CELL_LIMIT, skip=True):
    if item.get("text"):
        return item["text"]
    columns = [name for name in item["columns"]
               if not skip or not any(word in name for word in CONTEXT_SKIP_COLUMNS)]
    lines = [" | ".join(columns)]
    for row in item["rows"]:
        cells = []
        for name in columns:
            value = str(row.get(name, "")).replace("\r", " ").replace("\n", " ").strip()
            if cell_limit and len(value) > cell_limit:
                value = value[:cell_limit] + "…"
            cells.append(value)
        lines.append(" | ".join(cells))
    return "\n".join(lines)


def context_text(ontology_id: str, budget: int = CONTEXT_BUDGET) -> str:
    """The whole ontology as compact tables, for the rule-writing Agent.

    Every sheet is listed.  Sheets are inlined in ``CONTEXT_ORDER``; a sheet
    that no longer fits the budget is named with its row count so the Agent
    reads it with the RuleOntologySheet tool.  Long cells are cut at
    ``CELL_LIMIT`` characters; the tool returns them in full.
    """
    data = load(ontology_id)
    sheets = {item["sheet"]: item for item in data["context"]}
    sheets["业务规则"] = sheet(ontology_id, "业务规则")
    ordered = [name for name in CONTEXT_ORDER if name in sheets] + \
              [name for name in sheets if name not in CONTEXT_ORDER]
    parts = [f"# 本体：{data['name']}\n来源工作簿：{data['source']['file']}（sha256 {data['source']['sha256'][:12]}）\n"
             f"使用方：{data['usedBy']}"]
    used = len(parts[0])
    deferred = []
    for name in ordered:
        item = sheets[name]
        text = _table(item, cell_limit=0 if name == "业务规则" else CELL_LIMIT)
        block = f"\n## {name}（{len(item.get('rows') or [])} 行）\n{text}"
        if name != "业务规则" and used + len(block) > budget:
            deferred.append(f"{name}（{len(item.get('rows') or [])} 行）")
            continue
        parts.append(block)
        used += len(block)
    if deferred:
        parts.append("\n## 未内联的本体页\n以下页面因篇幅未放入上下文，需要时用 RuleOntologySheet 工具读取全文：" + "、".join(deferred))
    parts.append(f"\n（单元格超过 {CELL_LIMIT} 字的内容已截断，用 RuleOntologySheet 读取全文。）")
    return "".join(parts)


def full_sheet_text(ontology_id: str, name: str, offset: int = 0, limit: int = 200) -> dict:
    item = sheet(ontology_id, name)
    if item is None:
        return dict(status="not_found", message=f"本体中没有「{name}」页；可用页：{'、'.join(sheet_names(ontology_id))}")
    if item.get("text"):
        return dict(status="ok", sheet=name, text=item["text"])
    rows = item["rows"][offset:offset + limit]
    return dict(status="ok", sheet=name, columns=item["columns"], total=len(item["rows"]), offset=offset,
                rows=rows, more=offset + limit < len(item["rows"]))
