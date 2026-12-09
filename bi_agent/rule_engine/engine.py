"""Run a rule: its execution script judges, its output template words the result.

Script contract (``judge(ctx) -> dict``)::

    status   "triggered" | "not_triggered" | "insufficient" | "not_applicable"
    level    "极高" | "高" | "中" | "低" | ""     (optional, "" = 待核实 / none)
    vars     {name: value} for the output template          (optional)
    codes    metric codes used as evidence                   (optional)
    missing  inputs that were missing                        (optional)
    records  evidence records [{id, label, value, unit, …}]  (optional)
    data     anything else the calling card reads            (optional)

The template is the rule's *semantic output*: one sentence about the
ontology element the rule decides (the risk / problem / cause whose rule column
names it), following that element's 术语规范 (see ``semantics``).  It is
rendered with ``vars`` plus ``status``, ``level``, ``subject``, ``missing``,
``codes``, ``element`` (type / code / name / terms / levelRule),
``elementName`` and ``elementCode``; its text is returned as ``text`` and the
sentence's problems against the 术语规范 as ``semantic``.
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from typing import Any

from . import catalog, semantics, store, template
from .sandbox import ScriptError, compile_script, run_script

STATUSES = ("triggered", "not_triggered", "insufficient", "not_applicable")
STATUS_LABELS = dict(triggered="成立", not_triggered="不成立", insufficient="数据不足", not_applicable="不适用")
LEVELS = ("极高", "高", "中", "低", "")

_COMPILED: dict[str, Any] = {}


class RuleNotConfigured(LookupError):
    pass


@dataclass
class Outcome:
    ontology: str
    code: str
    status: str
    level: str = ""
    text: str = ""
    vars: dict = field(default_factory=dict)
    codes: list = field(default_factory=list)
    missing: list = field(default_factory=list)
    records: list = field(default_factory=list)
    data: dict = field(default_factory=dict)
    origin: str = ""
    element: dict = field(default_factory=dict)
    semantic: list = field(default_factory=list)

    def as_dict(self):
        return dict(ontology=self.ontology, code=self.code, status=self.status,
                    statusLabel=STATUS_LABELS.get(self.status, self.status), level=self.level, text=self.text,
                    vars=self.vars, codes=self.codes, missing=self.missing, records=self.records, data=self.data,
                    origin=self.origin, element=self.element, semantic=self.semantic)


def _compiled(script: str):
    key = hashlib.sha256(script.encode("utf-8")).hexdigest()
    code = _COMPILED.get(key)
    if code is None:
        code = compile_script(script)
        if len(_COMPILED) > 512:
            _COMPILED.clear()
        _COMPILED[key] = code
    return code


def _list(value, name):
    if value is None:
        return []
    if isinstance(value, (list, tuple)):
        return list(value)
    raise ScriptError(f"judge 返回的 {name} 必须是列表")


def normalise_result(raw) -> dict:
    if not isinstance(raw, dict):
        raise ScriptError("judge 必须返回 dict，例如 {'status': 'triggered', 'level': '高', 'vars': {...}}")
    status = raw.get("status")
    if status not in STATUSES:
        raise ScriptError(f"judge 返回的 status 必须是 {' / '.join(STATUSES)}，实际为 {status!r}")
    level = raw.get("level") or ""
    if level not in LEVELS:
        raise ScriptError(f"judge 返回的 level 必须是 极高 / 高 / 中 / 低 或空，实际为 {level!r}")
    variables = raw.get("vars") or {}
    if not isinstance(variables, dict):
        raise ScriptError("judge 返回的 vars 必须是 dict")
    data = raw.get("data") or {}
    if not isinstance(data, dict):
        raise ScriptError("judge 返回的 data 必须是 dict")
    records = _list(raw.get("records"), "records")
    if any(not isinstance(item, dict) for item in records):
        raise ScriptError("judge 返回的 records 每一项都必须是 dict")
    return dict(status=status, level=level, vars=variables, codes=[str(c) for c in _list(raw.get("codes"), "codes")],
                missing=[str(c) for c in _list(raw.get("missing"), "missing")], records=records, data=data)


def execute(script: str, tpl: str, ctx: dict, *, ontology: str = "", code: str = "", origin: str = "",
            element=None) -> Outcome:
    """Run ``script`` on ``ctx`` and render ``tpl``; raises ScriptError.

    ``element`` is the risk / problem / cause being worded; when omitted it is
    resolved from the rule and ``ctx['subject']``.
    """
    if element is None and ontology and code:
        element = semantics.element_for(ontology, code, ctx.get("subject"))
    result = normalise_result(run_script(_compiled(script), ctx))
    names = dict(result["vars"])
    names.update(status=result["status"], level=result["level"], subject=ctx.get("subject") or {},
                 missing=result["missing"], codes=result["codes"])
    names.update(semantics.template_names(element))
    text = template.render(tpl, names) if (tpl or "").strip() else ""
    return Outcome(ontology=ontology, code=code, text=text, origin=origin,
                   element=semantics.template_names(element)["element"],
                   semantic=semantics.lint(text, result["status"], element), **result)


def has_script(ontology_id: str, code: str) -> bool:
    return bool((store.get(ontology_id, code).get("script") or "").strip())


def run(ontology_id: str, code: str, ctx: dict, *, record: bool = True) -> Outcome:
    """Run the effective script and template of rule ``code`` of ``ontology_id``.

    Raises RuleNotConfigured when the rule has no script, ScriptError when the
    script or template fails.  The caller decides how a failure shows on its
    card; it must not fall back to a different judgement.
    """
    if catalog.rule(ontology_id, code) is None:
        raise RuleNotConfigured(f"本体 {ontology_id} 中没有业务规则 {code}")
    item = store.get(ontology_id, code)
    if not (item.get("script") or "").strip():
        raise RuleNotConfigured(f"业务规则 {code} 未在规则引擎配置执行脚本")
    if record:
        store.record_input(ontology_id, code, ctx)
    return execute(item["script"], item.get("template") or "", ctx, ontology=ontology_id, code=code,
                   origin=item.get("origin") or "")


def check(script: str, tpl: str, *, require_script: bool = True) -> list[str]:
    """Problems found without running: syntax and allowed grammar of both parts."""
    problems = []
    if (script or "").strip():
        try:
            compile_script(script)
        except ScriptError as exc:
            problems.append(f"执行脚本：{exc}")
    elif require_script:
        problems.append("执行脚本为空")
    if (tpl or "").strip():
        try:
            template.validate(tpl)
        except ScriptError as exc:
            problems.append(f"输出模版：{exc}")
    return problems


def failure_note(code: str, exc: Exception) -> str:
    """User-facing reason a card shows when a rule could not run."""
    if isinstance(exc, RuleNotConfigured):
        return f"规则引擎：{exc}"
    return f"规则引擎：业务规则 {code} 执行失败（{exc}）"
