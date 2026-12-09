"""Semantic output: what a rule's output template must say, and checking it.

An output template is not a SQL or data template.  It words the conclusion
about the ontology element the rule decides — the risk, problem or root cause
whose rule column (异常判定规则 / 判定规则 / 根因成立规则) names the rule — as
one sentence that follows that element's 术语规范 (terminology spec).

The global 360 ontology states a 术语规范 on each risk / cause / advice row,
for example “沿用本行风险名称。仅在触发条件成立时输出。” and “沿用本行根因
名称。证据不足标记“待核实”。”.  Ontologies without that column get the same
convention by element type (marked as the default).

The spec is turned into checks a rendered sentence must pass:

* one sentence: at most one 。／！／？, and only at the end; no line breaks;
* 沿用本行…名称: an established conclusion uses the element's own name;
* 仅在…成立时输出: nothing is output unless the rule is established;
* 证据不足标记“待核实”: an insufficient result says 待核实.
"""
from __future__ import annotations

import re

from . import catalog

# sheet → (type label, rule column, name column, description column, level column)
ELEMENT_SHEETS = {
    "风险": ("风险", "异常判定规则", "风险名称", "风险描述", "风险等级规则"),
    "问题": ("问题", "判定规则", "问题名称", "问题描述", "问题等级规则"),
    "根因": ("根因", "根因成立规则", "根因名称", "成立条件", ""),
}
DEFAULT_TERMS = {
    "风险": "沿用本行风险名称。仅在触发条件成立时输出。",
    "问题": "沿用本行问题名称。仅在判定成立时输出。",
    "根因": "沿用本行根因名称。证据不足标记“待核实”。",
}
_CODE_SPLIT = re.compile(r"[\s、,，;；/（）()]+")
_SENTENCE_END = re.compile(r"[。！？!?]")


def elements(ontology_id: str, code: str) -> list[dict]:
    """The risks / problems / causes whose rule column names rule ``code``."""
    found = []
    for item in catalog.load(ontology_id)["context"]:
        spec = ELEMENT_SHEETS.get(item["sheet"])
        if spec is None:
            continue
        kind, rule_column, name_column, desc_column, level_column = spec
        key = item["columns"][0] if item["columns"] else ""
        has_terms = "术语规范" in item["columns"]
        for row in item["rows"]:
            if code not in _CODE_SPLIT.split(row.get(rule_column) or ""):
                continue
            terms = (row.get("术语规范") or "").strip() if has_terms else ""
            found.append(dict(
                type=kind, sheet=item["sheet"], code=row.get(key, ""), name=row.get(name_column, ""),
                description=row.get(desc_column, "") if desc_column else "",
                levelRule=row.get(level_column, "") if level_column else "",
                output=row.get("输出", ""),
                terms=terms or DEFAULT_TERMS[kind],
                termsSource="本体术语规范" if terms else "默认（本体该页未提供术语规范，按全局本体 v2.1 同类约定）"))
    return found


def element_for(ontology_id: str, code: str, subject=None):
    """The element a run is about: the caller's subject code, else the rule's first element."""
    found = elements(ontology_id, code)
    wanted = str((subject or {}).get("code") or "") if isinstance(subject, dict) else ""
    for item in found:
        if wanted and item["code"] == wanted:
            return item
    return found[0] if found else None


def template_names(element) -> dict:
    """Names the output template can use for the element it words."""
    if not element:
        return dict(element={}, elementName="", elementCode="")
    public = {key: element[key] for key in ("type", "code", "name", "terms", "levelRule")}
    return dict(element=public, elementName=element["name"], elementCode=element["code"])


def requirements(element) -> list[str]:
    """Human-readable checks derived from the element's 术语规范."""
    if not element:
        return ["输出一句话（只在结尾用句号）"]
    terms = element["terms"]
    out = ["输出一句话（只在结尾用句号，不换行）"]
    if re.search(r"沿用本行.{0,4}名称", terms):
        out.append(f"成立时使用本行名称「{element['name']}」")
    if re.search(r"仅在.{0,8}成立时输出", terms):
        out.append("不成立、数据不足、不适用时不输出")
    if "待核实" in terms:
        out.append("数据不足时标记“待核实”")
    return out


def lint(text: str, status: str, element) -> list[str]:
    """Problems with a rendered sentence against the element's 术语规范."""
    text = (text or "").strip()
    problems = []
    terms = element["terms"] if element else ""
    if text:
        if "\n" in text:
            problems.append("输出包含换行，应为一句话")
        ends = _SENTENCE_END.findall(text)
        if len(ends) > 1 or (ends and not _SENTENCE_END.fullmatch(text[-1])):
            problems.append("输出不是一句话：句号只能出现在结尾一次，分句请用逗号或分号")
    if not element:
        return problems
    if status != "triggered" and text and re.search(r"仅在.{0,8}成立时输出", terms):
        problems.append(f"术语规范要求仅在成立时输出，当前状态为 {status} 却输出了「{text[:40]}」")
    if status == "triggered" and re.search(r"沿用本行.{0,4}名称", terms):
        if not text:
            problems.append(f"成立时没有输出，应输出关于「{element['name']}」的一句话")
        elif element["name"] and element["name"] not in text:
            problems.append(f"术语规范要求沿用本行名称，输出中没有「{element['name']}」")
    if status == "insufficient" and "待核实" in terms and "待核实" not in text:
        problems.append("术语规范要求证据不足时标记“待核实”，输出中没有")
    return problems
