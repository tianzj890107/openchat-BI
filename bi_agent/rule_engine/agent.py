"""The rule-writing Agent: tools, per-session state and its context header.

The Agent (``.claude/agents/rule-engine.md``) runs on open-claude like the
other agents.  Each chat session is bound to one ontology and gets the whole
ontology as context (``catalog.context_text``), not just the rule in focus.
It can read any sheet in full, read a rule's attributes / current script /
input sample, test a draft on that input, and submit a draft.  A draft is
never saved by the Agent: the page shows it and a person applies and saves it.
"""
from __future__ import annotations

import datetime as dt
import json
import threading

from . import catalog, engine, helpers, semantics, store, template
from .sandbox import ALLOWED_ATTRS, SAFE_BUILTINS, ScriptError

TOOL_NAMES = ["RuleOntologySheet", "RuleGet", "RuleTest", "RuleSubmitDraft"]
MAX_DRAFTS = 20


def _json(value) -> str:
    return json.dumps(value, ensure_ascii=False, default=str)


def contract_text() -> str:
    """The execution-script / output-template contract, shared by the page and the Agent."""
    builtins = ", ".join(name for name in SAFE_BUILTINS if name not in ("None", "True", "False"))
    helper_lines = "\n".join(f"- `{name}`：{text}" for name, text in helpers.DOC.items())
    filter_lines = "\n".join(f"- `{name}`：{text}" for name, text in template.FILTER_DOC.items())
    return f"""## 执行脚本约定（受限 Python）

```python
def judge(ctx):
    # ctx：调用方准备好的输入（指标值、参数、阈值等），按规则的「输入样例」读取
    ...
    return {{
        "status": "triggered",        # triggered 成立 / not_triggered 不成立 / insufficient 数据不足 / not_applicable 不适用
        "level": "高",                # 极高 / 高 / 中 / 低 / ""（空 = 等级待核实或无等级）
        "vars": {{"gap": 12.3}},       # 交给输出模版的变量
        "codes": ["R01"],             # 可选：作为证据的指标编码
        "missing": ["R01"],           # 可选：缺失的输入
        "records": [],                # 可选：证据记录 [{{"id", "label", "value", "unit", ...}}]
    }}
```

- 只能定义函数和常量；不允许 import、class、while、try、with、global、`**`（用 power()）、下划线开头的名称。
- 只能调用字典 / 列表 / 字符串的方法：{", ".join(sorted(ALLOWED_ATTRS))}。
- 可用内置函数：{builtins}。
- 可用辅助函数：
{helper_lines}
- 缺失值不能当 0：必要输入为 None 时返回 insufficient 并在 missing 中列出。
- 阈值优先读 ctx 中的 params / thresholds（来自本体），不要把本体已经给出的数字写死。

## 输出模版约定（语义输出）

- 输出模版不是 SQL 或数据模版，而是**语义输出**：针对该规则对应的本体元素（「风险」页的异常判定规则、「问题」页的判定规则、
  「根因」页的根因成立规则引用到本规则的那一行），按该行的「术语规范」输出**一句话**结论。
- 术语规范逐条落实：「沿用本行…名称」→ 成立时句子使用本行名称（用 `{{{{ elementName }}}}`，不要另起名字）；
  「仅在…成立时输出」→ 不成立 / 数据不足 / 不适用时什么都不输出；「证据不足标记“待核实”」→ 数据不足时输出中含“待核实”。
  本体某页没有术语规范列时按全局本体 v2.1 同类约定（风险 / 问题：沿用名称、仅成立时输出；根因：沿用名称、证据不足标记“待核实”）。
- 一句话：句号（。！？）只能在结尾出现一次，分句用逗号或分号；数字必须来自脚本 vars，不要编造。
  推荐写法：`{{{{ elementName }}}}：<关键数字与依据>。`
- 语法：`{{{{ 表达式 }}}}` 输出变量或表达式，例如 `{{{{ fmt(gap, '亿元') }}}}`、`{{{{ rate|pct }}}}`；
  `{{% if 条件 %}}…{{% elif 条件 %}}…{{% else %}}…{{% endif %}}`、`{{% for x in 列表 %}}…{{% endfor %}}`（可写 `for i, x in enumerate(列表)`）、`{{# 注释 #}}`；
- 可用名称：脚本返回的 vars，以及 status、level、subject、missing、codes，和输出对象 `element`（type / code / name / terms / levelRule）、
  `elementName`、`elementCode`；表达式中可用上面的辅助函数；
- 过滤器：
{filter_lines}
- 模版中的换行和每行首尾空白会被忽略，最终输出为一段文字；需要空格请写在行内。
- 试运行、保存和 Agent 提交草稿都会按术语规范检查输出，不通过的不能保存 / 提交。
"""


class Drafts:
    """Drafts submitted by the Agent in one chat session, newest last."""

    def __init__(self):
        self.items: list[dict] = []
        self.lock = threading.Lock()

    def add(self, draft: dict) -> dict:
        with self.lock:
            draft = dict(draft, id=f"D{len(self.items) + 1}", at=dt.datetime.now().isoformat(timespec="seconds"))
            self.items.append(draft)
            del self.items[:-MAX_DRAFTS]
            return draft

    def list(self) -> list[dict]:
        with self.lock:
            return list(self.items)


def sample_for(ontology_id: str, code: str):
    """The input to test a rule on: its last real input, else its built-in sample."""
    recorded = store.last_input(ontology_id, code)
    if recorded and isinstance(recorded.get("ctx"), dict):
        return recorded["ctx"], f"最近一次实际运行输入（{recorded.get('at', '')}）"
    sample = store.get(ontology_id, code).get("sample")
    if isinstance(sample, dict):
        return sample, "内置输入样例（单元测试夹具）"
    other, sample = store.any_sample(ontology_id)
    if isinstance(sample, dict):
        return sample, f"同本体规则 {other} 的内置输入样例（同一调用方传入的 ctx 结构相同，subject / params 按本规则调整）"
    return None, ""


def _shape(value, depth=0):
    """A compact type outline of a ctx value, for the Agent to see the input contract."""
    if depth > 3:
        return "…"
    if isinstance(value, dict):
        keys = list(value)[:40]
        out = {str(key): _shape(value[key], depth + 1) for key in keys}
        if len(value) > 40:
            out["…"] = f"共 {len(value)} 个键"
        return out
    if isinstance(value, list):
        return [_shape(value[0], depth + 1), f"共 {len(value)} 项"] if value else []
    if value is None:
        return None
    return type(value).__name__ if not isinstance(value, (int, float, str, bool)) or depth > 2 else value


class Toolkit:
    def __init__(self, ontology_id: str, focus: str = ""):
        catalog.load(ontology_id)
        self.ontology_id = ontology_id
        self.focus = focus
        self.drafts = Drafts()

    # -- tools ---------------------------------------------------------------
    def sheet(self, params):
        name = str(params.get("sheet") or "").strip()
        offset = max(0, int(params.get("offset") or 0))
        limit = min(300, max(1, int(params.get("limit") or 200)))
        return catalog.full_sheet_text(self.ontology_id, name, offset, limit)

    def get(self, params):
        code = str(params.get("code") or self.focus or "").strip()
        rule = catalog.rule(self.ontology_id, code)
        if rule is None:
            return dict(status="not_found", message=f"本体中没有业务规则 {code}")
        item = store.get(self.ontology_id, code)
        sample, source = sample_for(self.ontology_id, code)
        include_sample = bool(params.get("include_sample", True))
        return dict(
            status="ok", code=code, attributes=rule["fields"],
            outputElements=[dict(item, requirements=semantics.requirements(item))
                            for item in semantics.elements(self.ontology_id, code)],
            script=item.get("script") or "", template=item.get("template") or "",
            origin=store.ORIGINS.get(item.get("origin") or "", "未配置"), note=item.get("note") or "",
            inputSource=source or "无（该规则还没有运行过，也没有内置样例；请按调用方约定自行构造 ctx）",
            inputShape=_shape(sample) if sample is not None else None,
            input=sample if include_sample and sample is not None and len(_json(sample)) <= 60_000 else None,
            inputTruncated=bool(sample is not None and len(_json(sample)) > 60_000))

    def test(self, params):
        code = str(params.get("code") or self.focus or "").strip()
        if catalog.rule(self.ontology_id, code) is None:
            return dict(status="not_found", message=f"本体中没有业务规则 {code}")
        current = store.get(self.ontology_id, code)
        script = params.get("script") if params.get("script") is not None else current.get("script") or ""
        tpl = params.get("template") if params.get("template") is not None else current.get("template") or ""
        ctx = params.get("ctx")
        source = "调用时传入"
        if not isinstance(ctx, dict):
            ctx, source = sample_for(self.ontology_id, code)
        if not isinstance(ctx, dict):
            return dict(status="no_input", message="没有可用的测试输入：请通过 ctx 参数传入输入。")
        problems = engine.check(script, tpl)
        if problems:
            return dict(status="invalid", problems=problems)
        try:
            outcome = engine.execute(script, tpl, ctx, ontology=self.ontology_id, code=code)
        except ScriptError as exc:
            return dict(status="error", message=str(exc), inputSource=source)
        element = semantics.element_for(self.ontology_id, code, ctx.get("subject"))
        return dict(status="ok", inputSource=source, result=outcome.as_dict(),
                    semanticOk=not outcome.semantic, semanticProblems=outcome.semantic,
                    requirements=semantics.requirements(element),
                    outputElement=semantics.template_names(element)["element"] or None)

    def submit(self, params):
        code = str(params.get("code") or self.focus or "").strip()
        if catalog.rule(self.ontology_id, code) is None:
            return dict(status="rejected", message=f"本体中没有业务规则 {code}")
        script, tpl = str(params.get("script") or ""), str(params.get("template") or "")
        problems = engine.check(script, tpl)
        if problems:
            return dict(status="rejected", problems=problems, message="草稿未通过校验，请修正后重新提交。")
        tested = self.test(dict(code=code, script=script, template=tpl, ctx=params.get("ctx")))
        if tested.get("status") == "ok" and not tested.get("semanticOk"):
            return dict(status="rejected", problems=tested["semanticProblems"], test=tested,
                        message="输出不符合输出对象的术语规范（语义输出必须是一句话并遵守术语规范），请修正后重新提交。")
        draft = self.drafts.add(dict(code=code, name=catalog.rule_name(self.ontology_id, code), script=script,
                                     template=tpl, explanation=str(params.get("explanation") or "")[:4000],
                                     test=tested))
        return dict(status="submitted", draftId=draft["id"], test=tested,
                    message="草稿已提交到规则引擎页面，等待人工确认后应用并保存；未自动保存。")


SCHEMAS = [
    dict(name="RuleOntologySheet",
         description="读取当前本体任意一页的完整内容（不截断单元格），用于查看上下文中被截断或未内联的页面。"
                     "页名如：业务规则、指标、风险、问题、根因、行动建议、指标-风险-根因-行动建议链路、维度、实体关系等。",
         input_schema=dict(type="object", required=["sheet"], properties=dict(
             sheet=dict(type="string", description="页名"),
             offset=dict(type="integer", description="起始行，缺省 0"),
             limit=dict(type="integer", description="行数，缺省 200，最多 300")))),
    dict(name="RuleGet",
         description="读取一条业务规则：本体属性（只读）、输出对象（引用该规则的风险 / 问题 / 根因及其术语规范）、"
                     "当前执行脚本和输出模版、来源，以及测试输入（最近一次实际运行输入或内置样例）"
                     "和它的结构。写脚本前先用它确认 ctx 里有哪些键。",
         input_schema=dict(type="object", properties=dict(
             code=dict(type="string", description="规则编码，缺省为当前聚焦的规则"),
             include_sample=dict(type="boolean", description="是否返回完整输入样例，缺省 true")))),
    dict(name="RuleTest",
         description="在测试输入上运行执行脚本并渲染输出模版，返回 status / level / 输出文字 / vars 或错误，"
                     "以及语义输出检查（semanticOk / semanticProblems：是否一句话、是否符合输出对象的术语规范）。"
                     "不传 script / template 时测试当前已保存的版本；不传 ctx 时使用规则的测试输入。",
         input_schema=dict(type="object", properties=dict(
             code=dict(type="string", description="规则编码"),
             script=dict(type="string", description="要测试的执行脚本"),
             template=dict(type="string", description="要测试的输出模版"),
             ctx=dict(type="object", description="自定义测试输入（可选）")))),
    dict(name="RuleSubmitDraft",
         description="把执行脚本和输出模版作为草稿提交到规则引擎页面。会先校验并测试；草稿不会自动保存，由用户确认后应用。"
                     "每条规则完成后调用一次。",
         input_schema=dict(type="object", required=["code", "script", "template", "explanation"], properties=dict(
             code=dict(type="string", description="规则编码"),
             script=dict(type="string", description="执行脚本（定义 judge(ctx)）"),
             template=dict(type="string", description="输出模版：按输出对象术语规范输出的一句话语义结论"),
             explanation=dict(type="string", description="向用户说明：判定逻辑、用到的本体元素、阈值来源、与规则描述的对应关系"),
             ctx=dict(type="object", description="用于测试的输入（可选，缺省用规则的测试输入）")))),
]


def schemas():
    return [dict(schema) for schema in SCHEMAS]


def build_executors(toolkit: Toolkit):
    methods = dict(RuleOntologySheet=toolkit.sheet, RuleGet=toolkit.get, RuleTest=toolkit.test,
                   RuleSubmitDraft=toolkit.submit)

    def bind(method):
        def execute(params, cwd=""):
            try:
                return _json(method(params or {}))
            except (catalog.CatalogUnavailable, ScriptError, ValueError, KeyError) as exc:
                return _json(dict(status="error", message=str(exc)))
        return execute
    return {name: bind(method) for name, method in methods.items()}


def unbound_executor(params, cwd=""):
    return _json(dict(status="unavailable", message="该工具只在规则引擎的 Agent 对话中可用。"))


def context_header(ontology_id: str, focus: str = "") -> str:
    data = catalog.load(ontology_id)
    configured = sorted(store.configured(ontology_id))
    focus_line = f"当前聚焦的业务规则：{focus} {catalog.rule_name(ontology_id, focus)}" if focus else "当前没有聚焦的业务规则"
    return (f"# 当前能力：规则引擎 · 执行脚本与输出模版编写\n"
            f"- 本体：{data['name']}（{ontology_id}）\n- 使用方：{data['usedBy']}\n- {focus_line}\n"
            f"- 已配置执行脚本的规则：{'、'.join(configured) or '无'}\n\n"
            + contract_text() + "\n\n# 完整本体（只读上下文）\n\n" + catalog.context_text(ontology_id))
