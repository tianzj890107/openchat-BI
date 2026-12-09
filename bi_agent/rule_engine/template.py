"""Output templates: a small Jinja-style language over the script's result.

Syntax::

    {{ expression }}                      value of a sandboxed Python expression
    {{ expression | f2 }}                 followed by filters (see FILTERS)
    {% if expr %} … {% elif expr %} … {% else %} … {% endif %}
    {% for item in expr %} … {% endfor %}   (also: for a, b in expr)
    {# comment #}

Names come from the script result's ``vars`` plus ``status``, ``level`` and
``subject``.  Line breaks and the blanks at the start and end of each line are
dropped, so a template can be laid out on several lines and still renders one
sentence; put a needed blank inside the line.
"""
from __future__ import annotations

import re

from . import helpers
from .sandbox import ScriptError, eval_expression

_TOKEN = re.compile(r"({{.*?}}|{%.*?%}|{#.*?#})", re.S)
_FOR = re.compile(r"^for\s+([A-Za-z][A-Za-z0-9_]*(?:\s*,\s*[A-Za-z][A-Za-z0-9_]*)*)\s+in\s+(.+)$", re.S)
MAX_OUTPUT = 20_000
MAX_ITERATIONS = 2_000

FILTERS = {
    "f0": lambda value: helpers.fixed(value, 0),
    "f1": lambda value: helpers.fixed(value, 1),
    "f2": lambda value: helpers.fixed(value, 2),
    "f3": lambda value: helpers.fixed(value, 3),
    "f4": lambda value: helpers.fixed(value, 4),
    "pct": helpers.pct,
    "pct0": lambda value: helpers.pct(value, 0),
    "fmt": helpers.fmt,
    "int": lambda value: "—" if helpers.num(value) is None else str(int(helpers.num(value))),
    "default": lambda value: "—" if value is None or value == "" else value,
}
FILTER_DOC = {
    "f0 / f1 / f2 / f3 / f4": "固定 0～4 位小数，None 显示 —",
    "pct / pct0": "0～1 比例转百分比（1 位 / 0 位小数）",
    "fmt": "千分位并去掉末尾 0",
    "int": "取整数",
    "default": "None 或空串显示 —",
}


class _Node:
    __slots__ = ("kind", "text", "children", "branches", "targets", "otherwise")

    def __init__(self, kind, text=""):
        self.kind, self.text = kind, text
        self.children, self.branches, self.targets, self.otherwise = [], [], [], []


def _parse(source: str):
    root = _Node("root")
    stack = [root]

    def body():
        top = stack[-1]
        if top.kind == "if":
            return top.otherwise if top.text == "else" else top.branches[-1][1]
        return top.children

    for piece in _TOKEN.split(source or ""):
        if not piece:
            continue
        if piece.startswith("{#"):
            continue
        if piece.startswith("{{"):
            body().append(_Node("expr", piece[2:-2].strip()))
            continue
        if not piece.startswith("{%"):
            body().append(_Node("text", piece))
            continue
        tag = piece[2:-2].strip()
        word = tag.split(None, 1)[0] if tag else ""
        rest = tag[len(word):].strip()
        if word == "if":
            node = _Node("if")
            node.branches.append((rest, []))
            body().append(node)
            stack.append(node)
        elif word == "elif":
            if stack[-1].kind != "if" or stack[-1].text == "else":
                raise ScriptError("模版中 elif 没有对应的 if")
            stack[-1].branches.append((rest, []))
        elif word == "else":
            if stack[-1].kind != "if" or stack[-1].text == "else":
                raise ScriptError("模版中 else 没有对应的 if")
            stack[-1].otherwise = []
            stack[-1].text = "else"
        elif word == "endif":
            if stack[-1].kind != "if":
                raise ScriptError("模版中 endif 没有对应的 if")
            stack.pop()
        elif word == "for":
            match = _FOR.match(tag)
            if not match:
                raise ScriptError(f"模版 for 语句无法解析：{tag}")
            node = _Node("for", match.group(2).strip())
            node.targets = [name.strip() for name in match.group(1).split(",")]
            if any(name.startswith("_") for name in node.targets):
                raise ScriptError("模版变量不能以下划线开头")
            body().append(node)
            stack.append(node)
        elif word == "endfor":
            if stack[-1].kind != "for":
                raise ScriptError("模版中 endfor 没有对应的 for")
            stack.pop()
        else:
            raise ScriptError(f"模版不支持的语句：{{% {tag} %}}")
    if len(stack) != 1:
        raise ScriptError(f"模版中 {stack[-1].kind} 没有结束（缺少 end{stack[-1].kind}）")
    return root


def _split_filters(text: str):
    """“a | f2 | pct” → ("a", ["f2", "pct"]); a “|” inside brackets or quotes stays."""
    depth, quote, cut = 0, "", []
    for index, char in enumerate(text):
        if quote:
            if char == quote:
                quote = ""
            continue
        if char in "'\"":
            quote = char
        elif char in "([{":
            depth += 1
        elif char in ")]}":
            depth -= 1
        elif char == "|" and depth == 0:
            cut.append(index)
    if not cut:
        return text, []
    parts, start = [], 0
    for index in cut:
        parts.append(text[start:index])
        start = index + 1
    parts.append(text[start:])
    names = [part.strip() for part in parts[1:]]
    for name in names:
        if name not in FILTERS:
            raise ScriptError(f"模版不支持的过滤器：{name}（可用：{', '.join(FILTERS)}）")
    return parts[0], names


def _render(nodes, names, out, counter):
    for node in nodes:
        if node.kind == "text":
            out.append(node.text)
        elif node.kind == "expr":
            expression, filters = _split_filters(node.text)
            value = eval_expression(expression, names)
            for name in filters:
                value = FILTERS[name](value)
            out.append("" if value is None else str(value))
        elif node.kind == "if":
            for condition, body in node.branches:
                if eval_expression(condition, names):
                    _render(body, names, out, counter)
                    break
            else:
                _render(node.otherwise, names, out, counter)
        elif node.kind == "for":
            items = eval_expression(node.text, names)
            for item in items or []:
                counter[0] += 1
                if counter[0] > MAX_ITERATIONS:
                    raise ScriptError(f"模版循环次数超过 {MAX_ITERATIONS}")
                scope = dict(names)
                if len(node.targets) == 1:
                    scope[node.targets[0]] = item
                else:
                    values = list(item)
                    if len(values) != len(node.targets):
                        raise ScriptError(f"模版 for 解包数量不一致：{', '.join(node.targets)}")
                    scope.update(zip(node.targets, values))
                _render(node.children, scope, out, counter)
        if sum(len(piece) for piece in out) > MAX_OUTPUT:
            raise ScriptError(f"模版输出超过 {MAX_OUTPUT} 字符")


def validate(source: str) -> None:
    """Parse a template and check every expression is allowed (no evaluation)."""
    from .sandbox import compile_expression

    def walk(nodes):
        for node in nodes:
            if node.kind == "expr":
                expression, _ = _split_filters(node.text)
                compile_expression(expression)
            elif node.kind == "if":
                for condition, body in node.branches:
                    compile_expression(condition)
                    walk(body)
                walk(node.otherwise)
            elif node.kind == "for":
                compile_expression(node.text)
                walk(node.children)
    walk(_parse(source).children)


def render(source: str, names: dict) -> str:
    if not (source or "").strip():
        return ""
    for key in names:
        if key.startswith("_"):
            raise ScriptError(f"模版变量不能以下划线开头：{key}")
    out: list[str] = []
    _render(_parse(source).children, dict(names), out, [0])
    text = "".join(out)
    return "".join(line.strip() for line in text.splitlines())
