"""Rebuild the prototype fixture from API/AI组件出入参定义.md.

Pairing rules (see the incident on 2026-12-10 where a shared pending list let a
request in section 2 match a response from section 3):

* the document is split into per-card units: every ``###`` subsection, plus the
  ``## 1.`` block (首页五类风险) that has no ``###``;
* requests and responses only pair inside their own unit;
* one response may serve several requests in the same unit (总裁/产品部视角共用),
  and that is reported explicitly;
* unpaired requests, duplicate query scopes, missing ``componentType`` and
  payloads that do not match the component schema are hard errors.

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
DOC = ROOT / "API/AI组件出入参定义.md"
OUT = ROOT / "API/fixtures/cockpit-component-prototype.json"
VIEWPOINTS = {"总裁视角", "产品部视角"}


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
    return json.dumps({
        "cardId": request["cardId"],
        "filters": sorted(json.dumps(item, sort_keys=True) for item in request.get("filters") or []),
        "viewpoint": request["viewpoint"]["value"],
    }, sort_keys=True, ensure_ascii=False)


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


def build(text: str):
    fixture = {"requests": [], "payloads": {}}
    errors, shared = [], []
    seen: dict[str, str] = {}
    for title, body in units(text):
        blocks = parse_blocks(body)
        requests = [block for _, block in blocks if "cardId" in block and block.get("success") is not True]
        responses = [block for _, block in blocks if block.get("success") is True]
        if not requests:
            continue
        if not responses:
            errors.append(f"{title}: 有 {len(requests)} 个请求，但没有出参")
            continue
        if len(responses) == 1:
            pairs = [(request, responses[0]) for request in requests]
            if len(requests) > 1:
                shared.append(f"{title}: {len(requests)} 个请求共用 1 个出参")
        elif len(responses) == len(requests):
            pairs = list(zip(requests, responses))
        else:
            errors.append(f"{title}: 请求 {len(requests)} 个、出参 {len(responses)} 个，无法一一配对")
            continue
        for request, response in pairs:
            card_id = request.get("cardId", "")
            viewpoint = (request.get("viewpoint") or {}).get("value", "")
            if viewpoint not in VIEWPOINTS:
                errors.append(f"{title}: {card_id} 的 viewpoint={viewpoint!r} 不在 {sorted(VIEWPOINTS)}")
                continue
            key = scope_key(request)
            if key in seen:
                errors.append(f"{title}: {card_id}/{viewpoint} 与 {seen[key]} 的查询范围重复")
                continue
            seen[key] = title
            problem = check_component(request.get("componentType", ""), response.get("data"))
            if problem:
                errors.append(f"{title}: {card_id}/{viewpoint} 出参结构不符：{problem}")
                continue
            payload_key = f"{card_id}-{viewpoint}"
            fixture["requests"].append({
                "request": {name: request[name] for name in ("cardId", "filters", "viewpoint")},
                "payload": payload_key,
            })
            fixture["payloads"][payload_key] = {
                "componentType": request["componentType"],
                "data": response["data"],
            }
    return fixture, errors, shared


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true", help="rewrite the fixture")
    parser.add_argument("--out", help="write the fixture to this path instead of the repo default")
    parser.add_argument("--check", action="store_true", help="validate only (default)")
    args = parser.parse_args()
    text = DOC.read_text(encoding="utf-8")
    fixture, errors, shared = build(text)
    for line in shared:
        print(f"shared: {line}")
    for line in errors:
        print(f"error: {line}")
    cards = sorted({item["request"]["cardId"] for item in fixture["requests"]})
    print(f"cases={len(fixture['requests'])} cards={len(cards)} errors={len(errors)}")
    if errors and not args.out:
        return 1
    if args.write or args.out:
        target = Path(args.out) if args.out else OUT
        target.write_text(json.dumps(fixture, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"wrote {target}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
