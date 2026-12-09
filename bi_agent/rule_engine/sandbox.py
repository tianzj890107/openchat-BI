"""Restricted Python for rule execution scripts.

A rule script is a small Python module that defines ``judge(ctx)``.  ``ctx`` is
a plain dict the caller builds (metric values, parameters, thresholds …) and
``judge`` returns a dict (see ``engine.normalise_result``).  Scripts are
edited in the rule engine page, imported from a workbook or drafted by the
Agent, so they are validated before they are saved and again before they run:

* only a whitelisted subset of the Python grammar (no import, class, while,
  try, with, global, lambda-free ``**`` …);
* no name or attribute that starts with an underscore, and only whitelisted
  attribute methods of dicts, lists and strings;
* a fixed set of builtins plus the rule helpers in ``helpers``;
* a step budget, so a runaway loop stops instead of blocking a card refresh.

The same validator evaluates the expressions inside output templates.
"""
from __future__ import annotations

import ast
import sys
from typing import Any

from . import helpers

MAX_STEPS = 200_000
MAX_RANGE = 100_000
MAX_SOURCE = 60_000


class ScriptError(ValueError):
    """The script is not allowed or cannot run; the message is user-facing."""


_ALLOWED_NODES = (
    ast.Module, ast.FunctionDef, ast.arguments, ast.arg, ast.Return, ast.Assign, ast.AugAssign,
    ast.AnnAssign, ast.If, ast.For, ast.Break, ast.Continue, ast.Pass, ast.Expr, ast.BoolOp, ast.BinOp,
    ast.UnaryOp, ast.Compare, ast.Call, ast.keyword, ast.IfExp, ast.Dict, ast.List, ast.Tuple, ast.Set,
    ast.ListComp, ast.DictComp, ast.SetComp, ast.GeneratorExp, ast.comprehension, ast.Constant, ast.Name,
    ast.Subscript, ast.Slice, ast.Attribute, ast.JoinedStr, ast.FormattedValue, ast.Lambda, ast.Starred,
    ast.expr_context, ast.boolop, ast.cmpop, ast.unaryop, ast.Expression,
)
_ALLOWED_BINOPS = (ast.Add, ast.Sub, ast.Mult, ast.Div, ast.FloorDiv, ast.Mod)
# Methods a script may call on dicts, lists and strings.
ALLOWED_ATTRS = frozenset({
    "get", "items", "keys", "values", "append", "extend", "insert", "update", "setdefault", "copy", "pop",
    "count", "index", "sort", "startswith", "endswith", "replace", "strip", "lstrip", "rstrip", "split",
    "join", "lower", "upper", "format", "isdigit", "zfill",
})


def _range(*args):
    span = range(*args)
    if len(span) > MAX_RANGE:
        raise ScriptError(f"range 超过上限 {MAX_RANGE}")
    return span


SAFE_BUILTINS = {
    "abs": abs, "all": all, "any": any, "bool": bool, "dict": dict, "enumerate": enumerate,
    "filter": filter, "float": float, "int": int, "isinstance": isinstance, "len": len, "list": list,
    "map": map, "max": max, "min": min, "range": _range, "reversed": reversed, "round": round, "set": set,
    "sorted": sorted, "str": str, "sum": sum, "tuple": tuple, "zip": zip,
    "None": None, "True": True, "False": False,
}


def _check(tree: ast.AST, *, expression: bool = False) -> None:
    for node in ast.walk(tree):
        if not isinstance(node, _ALLOWED_NODES) and not isinstance(node, ast.operator):
            raise ScriptError(f"不允许的语法：{type(node).__name__}（第 {getattr(node, 'lineno', '?')} 行）")
        if isinstance(node, ast.BinOp) and not isinstance(node.op, _ALLOWED_BINOPS):
            raise ScriptError(f"不允许的运算符：{type(node.op).__name__}（第 {node.lineno} 行），乘方请用 power()")
        if isinstance(node, ast.AugAssign) and not isinstance(node.op, _ALLOWED_BINOPS):
            raise ScriptError(f"不允许的运算符：{type(node.op).__name__}（第 {node.lineno} 行）")
        if isinstance(node, ast.Name) and node.id.startswith("_"):
            raise ScriptError(f"不允许使用下划线开头的名称：{node.id}（第 {node.lineno} 行）")
        if isinstance(node, (ast.FunctionDef, ast.arg)):
            name = node.name if isinstance(node, ast.FunctionDef) else node.arg
            if name.startswith("_"):
                raise ScriptError(f"不允许使用下划线开头的名称：{name}")
        if isinstance(node, ast.FunctionDef) and node.decorator_list:
            raise ScriptError("不允许使用装饰器")
        if isinstance(node, ast.Attribute):
            if node.attr.startswith("_") or node.attr not in ALLOWED_ATTRS:
                raise ScriptError(f"不允许访问属性 .{node.attr}（第 {node.lineno} 行）；"
                                  f"可用方法：{', '.join(sorted(ALLOWED_ATTRS))}")
    if expression:
        return
    for node in tree.body:
        if isinstance(node, ast.FunctionDef):
            continue
        if isinstance(node, (ast.Assign, ast.AnnAssign)):
            continue
        if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant):
            continue  # docstring
        raise ScriptError(f"脚本顶层只能定义函数和常量（第 {node.lineno} 行）")
    if not any(isinstance(node, ast.FunctionDef) and node.name == "judge" for node in tree.body):
        raise ScriptError("脚本必须定义 judge(ctx) 函数")


def compile_script(source: str):
    """Validate and compile a rule script; returns the code object."""
    source = source or ""
    if not source.strip():
        raise ScriptError("执行脚本为空")
    if len(source) > MAX_SOURCE:
        raise ScriptError(f"执行脚本超过 {MAX_SOURCE} 字符")
    try:
        tree = ast.parse(source, mode="exec")
    except SyntaxError as exc:
        raise ScriptError(f"语法错误：{exc.msg}（第 {exc.lineno} 行）") from exc
    _check(tree)
    return compile(tree, "<rule-script>", "exec")


_EXPRESSION_CACHE: dict[str, Any] = {}


def compile_expression(source: str):
    code = _EXPRESSION_CACHE.get(source)
    if code is not None:
        return code
    try:
        tree = ast.parse(source.strip(), mode="eval")
    except SyntaxError as exc:
        raise ScriptError(f"模版表达式语法错误：{source.strip()}（{exc.msg}）") from exc
    _check(tree, expression=True)
    code = compile(tree, "<rule-template>", "eval")
    if len(_EXPRESSION_CACHE) < 4096:
        _EXPRESSION_CACHE[source] = code
    return code


def _globals() -> dict:
    scope = {"__builtins__": dict(SAFE_BUILTINS)}
    scope.update(helpers.PUBLIC)
    return scope


class _Budget:
    """Line-event budget for the running thread; restores any prior tracer."""

    def __init__(self, steps: int):
        self.left = steps
        self.previous = None

    def _trace(self, frame, event, arg):
        if frame.f_code.co_filename not in ("<rule-script>", "<rule-template>"):
            return None
        if event == "line":
            self.left -= 1
            if self.left < 0:
                raise ScriptError(f"执行步数超过上限 {MAX_STEPS}，请检查循环")
        return self._trace

    def __enter__(self):
        self.previous = sys.gettrace()
        sys.settrace(self._trace)
        return self

    def __exit__(self, *exc):
        sys.settrace(self.previous)
        return False


def run_script(code, ctx: dict) -> Any:
    scope = _globals()
    try:
        exec(code, scope)  # noqa: S102 — validated restricted AST
        judge = scope.get("judge")
        if not callable(judge):
            raise ScriptError("脚本必须定义 judge(ctx) 函数")
        with _Budget(MAX_STEPS):
            return judge(ctx)
    except ScriptError:
        raise
    except Exception as exc:  # noqa: BLE001 — the script's own error is reported to the author
        line = ""
        tb = exc.__traceback__
        while tb is not None:
            if tb.tb_frame.f_code.co_filename == "<rule-script>":
                line = f"（第 {tb.tb_lineno} 行）"
            tb = tb.tb_next
        raise ScriptError(f"脚本运行出错：{type(exc).__name__}: {exc}{line}") from exc


def eval_expression(source: str, names: dict) -> Any:
    code = compile_expression(source)
    scope = _globals()
    scope.update(names)
    try:
        with _Budget(MAX_STEPS):
            return eval(code, scope)  # noqa: S307 — validated restricted AST
    except ScriptError:
        raise
    except Exception as exc:  # noqa: BLE001
        raise ScriptError(f"模版表达式出错：{source.strip()} → {type(exc).__name__}: {exc}") from exc
