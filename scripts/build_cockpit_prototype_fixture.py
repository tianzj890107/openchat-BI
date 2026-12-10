"""Rebuild API/fixtures/cockpit-component-prototype.json from the contract doc.

The doc (API/AI组件出入参定义.md) carries one request/response pair per card and
viewpoint; this script extracts the JSON fences, drops the explanatory // comments
(string-aware) and pairs requests with the following response block.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOC = ROOT / "API/AI组件出入参定义.md"
OUT = ROOT / "API/fixtures/cockpit-component-prototype.json"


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


def fences(text: str):
    for block in re.findall(r"```plaintext\s*\n(.*?)```", text, flags=re.S):
        cleaned = strip_comments(block).strip()
        if not cleaned.startswith("{"):
            continue
        try:
            yield json.loads(cleaned)
        except json.JSONDecodeError:
            continue


def main() -> None:
    text = DOC.read_text(encoding="utf-8")
    fixture = {"requests": [], "payloads": {}}
    pending: list[dict] = []
    assigned = 0
    for block in fences(text):
        if block.get("success") is True and "data" in block:
            for request in pending:
                key = f"{request['cardId']}-{request['viewpoint']['value']}"
                fixture["requests"].append({
                    "request": {k: request[k] for k in ("cardId", "filters", "viewpoint")},
                    "payload": key,
                })
                fixture["payloads"][key] = {
                    "componentType": request.get("componentType", ""),
                    "data": block["data"],
                }
                assigned += 1
            pending = []
            continue
        if "cardId" in block:
            pending.append(block)
    print(f"cases={assigned} pending_without_response={len(pending)}")
    OUT.write_text(json.dumps(fixture, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {len(fixture['requests'])} cases -> {OUT}")


if __name__ == "__main__":
    main()
