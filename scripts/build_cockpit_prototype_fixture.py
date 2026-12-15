"""Align documented requests with the complete prototype responses.

Pairing rules (see the incident on 2026-12-10 where a shared pending list let a
request in section 2 match a response from section 3):

* the document is split into per-card units: every ``###`` subsection, plus the
  ``## 1.`` block (首页五类风险) that has no ``###``;
* requests and responses only pair inside their own unit;
* documented examples validate the response shape. The complete prototype
  fixture provides the rows and copy delivered to the frontend;
* every prototype scope must match a documented request, including explicitly
  shared viewpoints. Validation errors block every output path.

Usage:
    python scripts/build_cockpit_prototype_fixture.py --check   # validate only
    python scripts/build_cockpit_prototype_fixture.py --write   # rewrite fixture
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if not __package__:
    sys.path.insert(0, str(ROOT))

from bi_agent.cockpit.component_contract import (
    ANALYSIS_CARD_ID,
    ANALYSIS_STORAGE_IDS,
    CHILD_FIELDS,
    CUSTOMER_FIELDS,
    CUSTOMER_SUMMARIES,
    INSIGHT_TEMPLATES,
    MARKET_DATASETS,
    MIX_SERIES_RENAMES,
    PLAN_DEVIATION_CARD,
    SHIPMENT_CONFIRMATION_CARD,
    SHIPMENT_POWER_FIELD,
    adapt_component_data,
    is_amount_plan,
    market_contract_problem,
)

DOC = ROOT / "API/AI组件出入参定义.md"
OUT = ROOT / "API/provided/fixtures/cockpit-component-prototype.json"
VIEWPOINTS = ("总裁视角", "产品部视角")
SHARED_VIEWPOINTS = "总裁视角和产品部视角只有viewpoint不一样"


def strip_comments(text: str) -> str:
    out, i, in_string, escape = [], 0, False, False
    while i < len(text):
        ch = text[i]
        if in_string:
            out.append(ch)
            if escape:
                escape = False
            elif ch == "\\":
                escape = True
            elif ch == '"':
                in_string = False
            i += 1
            continue
        if ch == '"':
            in_string = True
            out.append(ch)
            i += 1
            continue
        if text.startswith("//", i):
            while i < len(text) and text[i] != "\n":
                i += 1
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def _first_json_object(text: str) -> str | None:
    start = text.find("{")
    if start < 0:
        return None
    depth, in_string, escape = 0, False, False
    for index in range(start, len(text)):
        ch = text[index]
        if in_string:
            if escape:
                escape = False
            elif ch == "\\":
                escape = True
            elif ch == '"':
                in_string = False
            continue
        if ch == '"':
            in_string = True
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return text[start:index + 1]
    return None


def parse_blocks(text: str):
    blocks = []
    for match in re.finditer(r"```plaintext\s*\n(.*?)(?:```|\Z)", text, flags=re.S):
        cleaned = strip_comments(match.group(1))
        raw = _first_json_object(cleaned)
        if raw is None:
            continue
        candidate = raw
        try:
            blocks.append((match.start(), json.loads(candidate)))
            continue
        except json.JSONDecodeError:
            pass
        repaired = re.sub(r",\s*([}\]])", r"\1", candidate)
        try:
            blocks.append((match.start(), json.loads(repaired)))
        except json.JSONDecodeError as exc:
            raise ValueError(f"unparsable JSON fence near {candidate[:120]!r}: {exc}") from exc
    return blocks


def units(text: str):
    """Split the document into (title, body) per card unit."""
    lines = text.splitlines(keepends=True)
    offsets, cursor = [], 0
    for line in lines:
        offsets.append(cursor)
        cursor += len(line)
    starts = []
    for index, line in enumerate(lines):
        if line.startswith("### ") or (line.startswith("## ") and line[3:4].isdigit() and "." in line[:6]
                                       and not line.startswith("## 分析服务接口")):
            starts.append((offsets[index], line.strip()))
    result = []
    for position, (start, title) in enumerate(starts):
        end = starts[position + 1][0] if position + 1 < len(starts) else len(text)
        body = text[start:end]
        # Skip the short "## 分析服务接口" style header without fences.
        if "```plaintext" in body:
            result.append((title, body))
    return result


def scope_key(request: dict) -> str:
    scope = {
        "cardId": request["cardId"],
        "filters": sorted(json.dumps(item, sort_keys=True) for item in request.get("filters") or []),
        "viewpoint": request["viewpoint"]["value"],
    }
    if request["cardId"] == ANALYSIS_CARD_ID:
        scope["nodeId"] = (request.get("node") or {}).get("nodeId")
    return json.dumps(scope, sort_keys=True, ensure_ascii=False)


def check_component(component_type: str, data) -> str | None:
    if not component_type:
        return "缺少 componentType"
    if component_type == "ai-summary-card":
        if not isinstance(data, dict) or not isinstance(data.get("content"), str):
            return "ai-summary-card 需包含字符串 content"
        return None
    if component_type == "table":
        slots = (data or {}).get("slots") if isinstance(data, dict) else None
        if not isinstance(slots, dict) or not isinstance(slots.get("tableFields"), list):
            return "table 需包含 slots.tableFields 数组"
        if not isinstance(data.get("rows"), list):
            return "table 需包含 rows 数组"
        return None
    if not isinstance(data, dict) or not isinstance(data.get("items"), list):
        return f"{component_type} 需包含 items 数组"
    return None


def check_revised_contract(card_id: str, data: dict, viewpoint: str) -> str | None:
    if card_id in MARKET_DATASETS:
        return market_contract_problem(card_id, data)
    if templates := INSIGHT_TEMPLATES.get(card_id):
        for item in data["items"]:
            if not isinstance(item, dict) or item.get("id") not in templates:
                return "风险洞察项缺少有效的 id"
            if item.get("templateId") != templates[item["id"]]:
                return f"{item['id']} 缺少或使用了错误的 templateId"
    if card_id in CUSTOMER_SUMMARIES:
        table = (data.get("datasets") or {}).get("table") or {}
        fields = [slot["identifierCode"] for slot in table.get("slots", {}).get("tableFields", [])]
        children = table.get("children", {}).get("slots", {}).get("tableFields", [])
        if tuple(fields) != CUSTOMER_FIELDS or tuple(slot["identifierCode"] for slot in children) != CHILD_FIELDS:
            return "客户主表或子表字段未对齐 MWh/万元契约"
        if not isinstance(table.get("rows"), list):
            return "客户表缺少 rows"
    datasets = data.get("datasets") or {}
    if card_id in MIX_SERIES_RENAMES:
        chart = datasets.get("stacked-bar") or {}
        fields = {
            "product-mix-summary": ("电芯", "PACK", "其他"),
            "customer-mix-summary": ("战略客户", "重点客户", "一般客户"),
            "regional-sales-mix-summary": ("国内", "海外") if viewpoint == "总裁视角"
            else ("运营商销售部", "集成商销售部"),
        }[card_id]
        slots = chart.get("slots") or {}
        if tuple(slot.get("identifierCode") for slot in slots.get("valueAxis", [])) != fields:
            return "结构变化图序列未对齐当前视角"
        if not isinstance(chart.get("rows"), list) or any(
            not re.fullmatch(r"截至\d{1,2}月", row.get("月份", "")) or not all(field in row for field in fields)
            for row in chart["rows"]
        ):
            return "结构变化图须使用累计月份和对应的序列字段"
    if card_id == PLAN_DEVIATION_CARD and not is_amount_plan(data):
        return "计划偏差缺少两条亿元金额序列"
    if card_id == SHIPMENT_CONFIRMATION_CARD:
        table = datasets.get("table") or {}
        fields = {slot.get("identifierCode") for slot in (table.get("slots") or {}).get("tableFields", [])}
        if not {SHIPMENT_POWER_FIELD, "滞留天数"} <= fields or not isinstance(table.get("rows"), list):
            return "出货确认缺少计划出货电量（GWh）或滞留天数"
        for row in table["rows"]:
            power, delay = row.get(SHIPMENT_POWER_FIELD), row.get("滞留天数")
            if not isinstance(power, dict) or power.get("unit") != "GWh" or not isinstance(delay, dict):
                return "出货确认电量和滞留天数应按指标单元格返回"
    return None


def build(text: str, prototype: dict):
    fixture = {"requests": [], "payloads": {}}
    errors, notes = [], []
    complete_cases = {scope_key(case["request"]): case for case in prototype["requests"]}
    if len(complete_cases) != len(prototype["requests"]):
        return fixture, ["完整原型样例中存在重复查询范围"], notes
    seen: dict[str, str] = {}
    accepted = {}
    payloads = dict(prototype["payloads"])
    for title, body in units(text):
        if "已删" in title:
            continue
        try:
            blocks = parse_blocks(body)
        except ValueError as exc:
            errors.append(f"{title}: {exc}")
            continue
        requests = [block for _, block in blocks if "cardId" in block and block.get("success") is not True]
        responses = [block for _, block in blocks if block.get("success") is True]
        if not requests:
            continue
        identities = {
            (request["cardId"], (request.get("node") or {}).get("nodeId")) for request in requests
        }
        if len(identities) != 1:
            errors.append(f"{title}: 同一章节含多个卡片或节点，无法确认出参归属")
            continue
        if len(requests) == 1 and len(responses) == 1 and SHARED_VIEWPOINTS in body:
            declared_view = (requests[0].get("viewpoint") or {}).get("value")
            if declared_view in VIEWPOINTS:
                other_view = next(view for view in VIEWPOINTS if view != declared_view)
                requests.append({**requests[0], "viewpoint": {"label": other_view, "value": other_view}})
        if not responses:
            errors.append(f"{title}: 有 {len(requests)} 个请求，但没有出参")
            continue
        if len(responses) == 1:
            pairs = [(request, responses[0]) for request in requests]
            if len(requests) > 1:
                notes.append(f"{title}: {len(requests)} 个请求共用 1 个出参示例")
        elif len(responses) == len(requests):
            pairs = list(zip(requests, responses))
        else:
            errors.append(f"{title}: 请求 {len(requests)} 个、出参 {len(responses)} 个，无法一一配对")
            continue
        for request, response in pairs:
            card_id = request.get("cardId", "")
            viewpoint = (request.get("viewpoint") or {}).get("value", "")
            if viewpoint not in VIEWPOINTS:
                errors.append(f"{title}: {card_id} 的 viewpoint={viewpoint!r} 不在 {VIEWPOINTS}")
                continue
            if card_id == ANALYSIS_CARD_ID and (request.get("node") or {}).get("nodeId") not in ANALYSIS_STORAGE_IDS:
                errors.append(f"{title}: {card_id} 缺少有效的 node.nodeId")
                continue
            key = scope_key(request)
            if key in seen:
                errors.append(f"{title}: {card_id}/{viewpoint} 与 {seen[key]} 的查询范围重复")
                continue
            seen[key] = title
            complete_case = complete_cases.get(key)
            if complete_case is None:
                errors.append(f"{title}: {card_id}/{viewpoint} 缺少相同查询范围的完整原型样例")
                continue
            payload_key = complete_case["payload"]
            complete_payload = prototype["payloads"][payload_key]
            component_type = complete_payload["componentType"]
            declared_type = request.get("componentType")
            if declared_type and declared_type != component_type:
                errors.append(f"{title}: {card_id}/{viewpoint} 的 componentType 与原型不符"
                              f"（{declared_type} / {component_type}）")
                continue
            if not declared_type:
                notes.append(f"{title}: {card_id}/{viewpoint} 使用完整原型定义的 {component_type}")
            problem = check_component(component_type, response.get("data")) or check_revised_contract(card_id, response["data"], viewpoint)
            if problem:
                errors.append(f"{title}: {card_id}/{viewpoint} 出参结构不符：{problem}")
                continue
            complete_data = adapt_component_data(card_id, complete_payload["data"])
            problem = check_component(component_type, complete_data) or check_revised_contract(card_id, complete_data, viewpoint)
            if problem:
                errors.append(f"{title}: {card_id}/{viewpoint} 完整原型结构不符：{problem}")
                continue
            if response["data"] != complete_data:
                notes.append(f"{title}: {card_id}/{viewpoint} 保留完整原型出参")
            payloads[payload_key] = {**complete_payload, "data": complete_data}
            keys = ("cardId", "filters", "viewpoint", "node") if card_id == ANALYSIS_CARD_ID else ("cardId", "filters", "viewpoint")
            accepted[key] = {
                "request": {name: request[name] for name in keys},
                "payload": payload_key,
            }

    for key in complete_cases.keys() - seen.keys():
        request = complete_cases[key]["request"]
        errors.append(f"{request['cardId']}/{request['viewpoint']['value']} 缺少文档入参")
    fixture["requests"] = [accepted[key] for key in complete_cases if key in accepted]
    referenced = {case["payload"] for case in fixture["requests"]}
    fixture["payloads"] = {
        key: payload for key, payload in payloads.items() if key in referenced
    }
    return fixture, errors, notes


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true", help="rewrite the fixture")
    parser.add_argument("--out", help="write the validated fixture to this path")
    parser.add_argument("--check", action="store_true", help="validate only (default)")
    args = parser.parse_args()
    if args.check and (args.write or args.out):
        parser.error("--check cannot be combined with --write or --out")
    text = DOC.read_text(encoding="utf-8")
    prototype = json.loads(OUT.read_text(encoding="utf-8"))
    fixture, errors, notes = build(text, prototype)
    for line in notes:
        print(f"note: {line}")
    for line in errors:
        print(f"error: {line}")
    cards = sorted({item["request"]["cardId"] for item in fixture["requests"]})
    print(f"cases={len(fixture['requests'])} cards={len(cards)} errors={len(errors)}")
    if errors:
        return 1
    if args.write or args.out:
        target = Path(args.out) if args.out else OUT
        target.write_text(json.dumps(fixture, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"wrote {target}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
