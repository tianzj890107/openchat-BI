"""规则引擎：沙箱、模版、存储、导入导出、Agent 工具、接口与驾驶舱卡片接入。"""
from __future__ import annotations

import io
import json
from pathlib import Path

import openpyxl
import pytest

from bi_agent.rule_engine import agent, catalog, engine, store, template, workbook
from bi_agent.rule_engine.sandbox import ScriptError, compile_script, run_script

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def data_dir(tmp_path, monkeypatch):
    monkeypatch.delenv("RULE_ENGINE_DIR", raising=False)
    store.configure(tmp_path)
    yield tmp_path / "dataset" / "rule_engine"
    store._DATA_DIR = None  # noqa: SLF001 — back to built-in only for other tests
    store._CACHE.clear()  # noqa: SLF001


# ---- sandbox -----------------------------------------------------------------

@pytest.mark.parametrize("source, message", [
    ("import os\ndef judge(ctx):\n    return {}", "Import"),
    ("def judge(ctx):\n    return ctx.__class__", "属性"),
    ("def judge(ctx):\n    return __import__('os')", "下划线"),
    ("def judge(ctx):\n    while True:\n        pass", "While"),
    ("def judge(ctx):\n    return 10 ** 10", "power"),
    ("def judge(ctx):\n    try:\n        return 1\n    except Exception:\n        return 2", "Try"),
    ("class A:\n    pass\ndef judge(ctx):\n    return {}", "ClassDef"),
    ("def helper(ctx):\n    return {}", "judge"),
    ("print('x')\ndef judge(ctx):\n    return {}", "顶层"),
    ("def judge(ctx):\n    return open('x')", None),
])
def test_sandbox_rejects_unsafe_scripts(source, message):
    with pytest.raises(ScriptError) as error:
        run_script(compile_script(source), {})
    if message:
        assert message in str(error.value)


def test_sandbox_stops_runaway_loops_and_reports_the_line():
    code = compile_script("def judge(ctx):\n    total = 0\n    for a in range(100000):\n"
                          "        for b in range(100000):\n            total += 1\n    return total")
    with pytest.raises(ScriptError, match="步数|range"):
        run_script(code, {})
    code = compile_script("def judge(ctx):\n    x = 1\n    return ctx['missing']")
    with pytest.raises(ScriptError, match="第 3 行"):
        run_script(code, {})


def test_sandbox_allows_helpers_comprehensions_and_dict_methods():
    code = compile_script(
        "def judge(ctx):\n"
        "    values = [num(v) for v in ctx['values']]\n"
        "    kept = sorted([v for v in values if v is not None], key=lambda v: -v)\n"
        "    return {'status': 'triggered', 'vars': {'top': kept[0], 'pct': pct(div(1, 4)), 'x': ctx.get('y', 3)}}")
    assert run_script(code, {"values": ["1", None, 2.5, "x"]})["vars"] == {"top": 2.5, "pct": "25.0%", "x": 3}


# ---- templates ---------------------------------------------------------------

def test_template_language_and_line_joining():
    text = template.render(
        """{% if status == 'triggered' %}
        共 {{ count }} 项：
        {% for item in items %}{{ item['name'] }} {{ item['rate']|pct }}{% if item['note'] %}（{{ item['note'] }}）{% endif %}；{% endfor %}
        {% elif status == 'insufficient' %}数据不足{% else %}未成立{% endif %}
        {# 注释不输出 #}金额 {{ fmt(amount, '亿元') }}、{{ amount|f1 }}、{{ volume_phrase('金额', none, '亿元', 3, 3) }}""",
        dict(status="triggered", count=2, items=[dict(name="A", rate=0.125, note=""), dict(name="B", rate=None, note="x")],
             amount=1234.5, none=None))
    assert text == "共 2 项：A 12.5%；B —（x）；金额 1,234.5 亿元、1234.5、预测金额待核实"
    assert template.render("{% if a %}1{% elif b %}2{% else %}3{% endif %}", dict(a=0, b=0)) == "3"


@pytest.mark.parametrize("source", ["{% if x %}open", "{% endfor %}", "{{ x | nope }}", "{{ x.__class__ }}",
                                    "{% while x %}{% endwhile %}", "{% else %}"])
def test_template_rejects_bad_syntax(source):
    with pytest.raises(ScriptError):
        template.validate(source)


# ---- catalog and built-in scripts ---------------------------------------------

def test_catalog_has_the_three_ontologies_and_full_rule_pages():
    assert catalog.ontology_ids() == ["opportunity-v3", "sales-shipment", "global-360"]
    for ontology_id in catalog.ontology_ids():
        data = catalog.load(ontology_id)
        assert data["ruleColumns"][:3] == ["规则编码", "规则名称", "规则描述"]
        assert data["rules"] and all(rule["code"] for rule in data["rules"])
        context = catalog.context_text(ontology_id)
        # Every rule is in the Agent's context; every other sheet is inlined or named.
        assert all(rule["code"] in context for rule in data["rules"])
        assert all(item["sheet"] in context for item in data["context"])
    assert catalog.load("global-360")["source"]["file"].endswith("v2.1元数据对齐版.xlsx")


def test_every_builtin_script_belongs_to_its_ontology_and_runs_on_its_sample():
    for folder in (ROOT / "bi_agent/rule_engine/assets/scripts").iterdir():
        for path in folder.glob("*.py"):
            code = path.stem
            assert catalog.rule(folder.name, code), f"{folder.name}/{code} 不在本体业务规则页"
            item = store.builtin(folder.name, code)
            assert engine.check(item["script"], item["template"]) == []
            assert isinstance(item["sample"], dict), f"{folder.name}/{code} 缺少内置输入样例"
            outcome = engine.execute(item["script"], item["template"], item["sample"])
            assert outcome.status in engine.STATUSES


def test_migrated_rule_words_the_card_sentence():
    item = store.builtin("opportunity-v3", "BR-A11")
    outcome = engine.execute(item["script"], item["template"], item["sample"], ontology="opportunity-v3",
                             code="BR-A11")
    assert outcome.status == "triggered" and outcome.level == "高"
    assert outcome.text == "商机推进超期，影响签单：300 条商机出现严重超期，预测金额 123.46 亿元，预测电量 45.60 GWh。"


# ---- store ---------------------------------------------------------------------

def test_saved_script_overrides_builtin_keeps_history_and_changes_digest(data_dir):
    before = store.digest("sales-shipment")
    builtin = store.get("sales-shipment", "BR-A06")
    assert builtin["origin"] == "builtin"
    store.save("sales-shipment", "BR-A06", script=builtin["script"], template="履约率 {{ o03|pct }}",
               origin="manual", author="测试", note="改模版")
    item = store.get("sales-shipment", "BR-A06")
    assert item["origin"] == "manual" and item["template"] == "履约率 {{ o03|pct }}" and item["hasBuiltin"]
    assert store.digest("sales-shipment") != before
    assert [entry["note"] for entry in store.history("sales-shipment", "BR-A06")] == ["改模版"]
    assert (data_dir / "sales-shipment.json").exists()
    with pytest.raises(KeyError):
        store.save("sales-shipment", "BR-NOPE", script="", template="", origin="manual")


def test_unconfigured_store_uses_builtin_only():
    assert not store.is_configured()
    assert store.get("sales-shipment", "BR-A01")["origin"] == "builtin"
    assert store.history("sales-shipment", "BR-A01") == []


# ---- workbook import / export ---------------------------------------------------

def _rows(content):
    sheet = openpyxl.load_workbook(io.BytesIO(content))["业务规则"]
    return [list(row) for row in sheet.iter_rows(values_only=True)]


def test_export_then_import_updates_only_script_and_template(data_dir):
    content = workbook.export("sales-shipment")
    rows = _rows(content)
    header = rows[0]
    assert header[-3:] == ["输出对象（只读）", "执行脚本", "输出模版"] and header[0] == "规则编码"
    by_code = {row[0]: row for row in rows[1:]}
    assert by_code["BR-A06"][-2].startswith('"""IS06')
    book = openpyxl.load_workbook(io.BytesIO(content))
    sheet = book["业务规则"]
    for row in sheet.iter_rows(min_row=2):
        if row[0].value == "BR-A06":
            row[len(header) - 1].value = "{{ elementName }}：履约率 {{ o03|pct }}（导入）。"
            row[1].value = "改过的规则名称"
        elif row[0].value == "BR-A04":
            # Not one sentence led by the problem's name: breaks the 术语规范.
            row[len(header) - 1].value = "超期 {{ s05 }}。占比 {{ s08 }}。"
        elif row[0].value == "BR-A08":
            row[len(header) - 2].value = "def judge(ctx):\n    import os"
    buffer = io.BytesIO()
    book.save(buffer)
    preview = workbook.preview("sales-shipment", buffer.getvalue())
    changed = [item["code"] for item in preview["apply"] if not item["unchanged"]]
    assert changed == ["BR-A06"]
    assert sorted(item["code"] for item in preview["errors"]) == ["BR-A04", "BR-A08"]
    assert "语义输出" in next(item["message"] for item in preview["errors"] if item["code"] == "BR-A04")
    assert any(item["code"] == "BR-A06" and "规则名称" in item["message"] for item in preview["warnings"])
    result = workbook.apply("sales-shipment", buffer.getvalue(), author="测试")
    assert result["saved"] == ["BR-A06"]
    assert store.get("sales-shipment", "BR-A06")["origin"] == "import"
    assert catalog.rule("sales-shipment", "BR-A06")["fields"]["规则名称"] != "改过的规则名称"


def test_import_accepts_the_ontology_workbook_with_two_added_columns(data_dir):
    book = openpyxl.Workbook()
    sheet = book.active
    sheet.title = "业务规则"
    sheet.append(["规则编码", "规则名称", "执行脚本", "输出模板"])
    sheet.append(["BR-C13", "x", "def judge(ctx):\n    return {'status': 'not_triggered'}", "无"])
    buffer = io.BytesIO()
    book.save(buffer)
    assert workbook.apply("sales-shipment", buffer.getvalue())["saved"] == ["BR-C13"]
    with pytest.raises(workbook.ImportRejected, match="执行脚本"):
        empty = openpyxl.Workbook()
        empty.active.title = "业务规则"
        empty.active.append(["规则编码"])
        out = io.BytesIO()
        empty.save(out)
        workbook.preview("sales-shipment", out.getvalue())


# ---- agent toolkit -------------------------------------------------------------

def test_agent_toolkit_reads_tests_and_submits_drafts_without_saving(data_dir):
    toolkit = agent.Toolkit("sales-shipment", "BR-A06")
    rule = toolkit.get({})
    assert rule["attributes"]["规则编码"] == "BR-A06" and rule["script"] and rule["inputShape"]
    tested = toolkit.test({})
    assert tested["status"] == "ok" and tested["result"]["status"] in engine.STATUSES
    bad = toolkit.submit(dict(code="BR-A06", script="def judge(ctx):\n    import os", template="", explanation="x"))
    assert bad["status"] == "rejected"
    script = "def judge(ctx):\n    return {'status': 'triggered', 'level': '中', 'vars': {'v': 1}}"
    # The output template is the problem's semantic sentence: without the
    # problem's own name it breaks the 术语规范 and is rejected.
    unnamed = toolkit.submit(dict(code="BR-A06", script=script, template="值 {{ v }}", explanation="说明"))
    assert unnamed["status"] == "rejected" and "订单履约率偏低" in "".join(unnamed["problems"])
    ok = toolkit.submit(dict(code="BR-A06", script=script, template="{{ elementName }}：值 {{ v }}。",
                             explanation="说明"))
    assert ok["status"] == "submitted" and ok["test"]["result"]["text"] == "订单履约率偏低：值 1。"
    assert ok["test"]["semanticOk"] and ok["test"]["outputElement"]["code"] == "IS06"
    assert toolkit.drafts.list()[0]["code"] == "BR-A06"
    assert store.get("sales-shipment", "BR-A06")["origin"] == "builtin"  # nothing saved
    header = agent.context_header("sales-shipment", "BR-A06")
    assert "执行脚本约定" in header and "## 业务规则" in header and "## 问题" in header
    sheet = toolkit.sheet(dict(sheet="根因", limit=2))
    assert sheet["status"] == "ok" and len(sheet["rows"]) == 2
    executors = agent.build_executors(toolkit)
    assert json.loads(executors["RuleGet"](dict(code="BR-NOPE")))["status"] == "not_found"


# ---- HTTP API --------------------------------------------------------------------

@pytest.fixture
def client(data_dir):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from bi_agent.rule_engine.router import build_router
    app = FastAPI()
    app.include_router(build_router())
    return TestClient(app)


def test_api_lists_shows_saves_tests_and_exports(client):
    ontologies = client.get("/api/rule-engine/ontologies").json()["ontologies"]
    assert {item["id"] for item in ontologies} == {"opportunity-v3", "sales-shipment", "global-360"}
    assert next(item for item in ontologies if item["id"] == "opportunity-v3")["scripted"] == 3
    rules = client.get("/api/rule-engine/ontologies/opportunity-v3/rules").json()["rules"]
    assert next(rule for rule in rules if rule["code"] == "BR-A01")["origin"] == "builtin"
    detail = client.get("/api/rule-engine/ontologies/opportunity-v3/rules/BR-A01").json()
    assert detail["attributes"]["规则编码"] == "BR-A01" and detail["hasBuiltin"]
    assert any(ref["code"] == "RK01" for ref in detail["references"])
    run = client.post("/api/rule-engine/ontologies/opportunity-v3/rules/BR-A01/test", json={}).json()
    assert run["status"] == "ok" and run["result"]["status"] in engine.STATUSES
    rejected = client.post("/api/rule-engine/ontologies/opportunity-v3/rules/BR-A01",
                           json=dict(script="import os", template=""))
    assert rejected.status_code == 422 and rejected.json()["problems"]
    saved = client.post("/api/rule-engine/ontologies/opportunity-v3/rules/BR-A01",
                        json=dict(script=detail["script"], note="t",
                                  template=detail["template"].replace("{{ elementName }}：", "{{ elementName }}（已复核）：")))
    assert saved.json()["ok"]
    assert client.get("/api/rule-engine/ontologies/opportunity-v3/rules/BR-A01/history").json()["history"]
    assert client.post("/api/rule-engine/ontologies/opportunity-v3/rules/BR-A01/restore-builtin").json()["ok"]
    exported = client.get("/api/rule-engine/ontologies/global-360/template.xlsx")
    assert exported.status_code == 200 and _rows(exported.content)[0][-2:] == ["执行脚本", "输出模版"]
    assert client.get("/api/rule-engine/ontologies/nope/rules").status_code == 404


# ---- cockpit cards run the engine --------------------------------------------------

def test_sales_shipment_card_uses_the_saved_rule_and_never_falls_back(data_dir):
    import test_cockpit_sales_shipment as fixtures
    from bi_agent.cockpit import sales_shipment as ss
    data = ss.collect("2025", fixtures.MEASURED, database=fixtures.fake_database())

    def candidate(code):
        result = ss.evaluate(json.loads(json.dumps(data, default=str)), ss.load_config(), fixtures.MEASURED)
        return {item["code"]: item for item in result["riskCandidates"]}[code]

    builtin = candidate("IS06")
    store.save("sales-shipment", "BR-A06",
               script="def judge(ctx):\n    return {'status': 'triggered', 'level': '高', 'vars': {'o03': 0.5}}",
               template="履约率 {{ o03|pct }}（引擎）", origin="manual")
    edited = candidate("IS06")
    assert edited["ruleStatus"] == "triggered" and edited["level"] == "高"
    assert edited["description"] == "履约率 50.0%（引擎）" != builtin["description"]
    store.save("sales-shipment", "BR-A06", script="def judge(ctx):\n    return ctx['nope']", template="",
               origin="manual")
    broken = candidate("IS06")
    assert broken["ruleStatus"] == "insufficient"
    assert "BR-A06" in broken["missingEvidence"][0] and "执行失败" in broken["missingEvidence"][0]


def test_opportunity_card_reports_a_rule_that_cannot_run(data_dir):
    import test_cockpit_opportunity_v2 as fixtures
    from bi_agent.cockpit import opportunity_v2 as v2
    store.save("opportunity-v3", "BR-A01", script="", template="", origin="manual")
    value = v2.evaluate(fixtures._data(targets=dict(amount=100.0, energy=100.0, byProduct={}, byAccount={})))
    assert "RK01" not in {risk["code"] for risk in value["risks"]}
    assert any("BR-A01" in note for note in value["result"]["limitations"])
    rk01 = {item["code"]: item for item in value["riskCandidates"]}["RK01"]
    assert rk01["ruleStatus"] == "insufficient" and "BR-A01" in rk01["missingEvidence"][0]


# ---- web app wiring (page and Agent session; no model call) ------------------------

def test_app_serves_the_page_and_builds_an_ontology_wide_agent_session(data_dir):
    from open_claude.agent_def import get_agent_def_registry, load_agent_defs
    from open_claude.tools import register_tool
    from bi_agent.web import app as web

    page = web.rule_engine_page()
    html = page.body.decode("utf-8")
    assert "<title>规则引擎</title>" in html and "@@" not in html
    load_agent_defs(str(ROOT))
    definition = get_agent_def_registry().get(web.RULE_ENGINE_AGENT_NAME)
    assert definition is not None and set(definition.tools) == set(agent.TOOL_NAMES)
    for schema in agent.schemas():
        register_tool(schema, agent.unbound_executor)
    web.STATE.cwd = str(ROOT)
    session, toolkit = web._rule_engine_session("rule-engine-test", "sales-shipment", "BR-A06")
    assert toolkit.ontology_id == "sales-shipment" and toolkit.focus == "BR-A06"
    assert "## 业务规则" in session.system_prompt and "## 根因" in session.system_prompt
    assert web._rule_engine_session("rule-engine-test", "sales-shipment", "BR-A08")[1] is toolkit
    other = web._rule_engine_session("rule-engine-test", "global-360", "")[1]
    assert other is not toolkit and other.ontology_id == "global-360"
    assert web.rule_engine_drafts("rule-engine-test").body == b'{"drafts":[]}'
    with web._RULE_ENGINE_LOCK:
        web._RULE_ENGINE_SESSIONS.clear()


# ---- semantic output -----------------------------------------------------------

def test_output_elements_carry_the_ontology_terminology_spec():
    from bi_agent.rule_engine import semantics
    # Global v2.1 states 术语规范 on each risk / cause row.
    risk = semantics.elements("global-360", "BR-A01")
    assert risk and risk[0]["type"] == "风险" and risk[0]["code"] == "RK01"
    assert risk[0]["terms"] == "沿用本行风险名称。仅在触发条件成立时输出。" and risk[0]["termsSource"] == "本体术语规范"
    # V4 has no 术语规范 column: the v2.1 convention for the same type applies.
    cause = semantics.element_for("sales-shipment", "BR-C04", {"code": "RC04"})
    assert cause["name"] == "发货周期超标杆" and "待核实" in cause["terms"] and cause["termsSource"].startswith("默认")
    # 口径规则 decide no element and need no semantic output.
    assert semantics.elements("global-360", "BR-Q01") == []


def test_semantic_lint_follows_the_terminology_spec():
    from bi_agent.rule_engine import semantics
    risk = semantics.element_for("opportunity-v3", "BR-A01", {"code": "RK01"})
    assert semantics.lint("商机预测覆盖不足：缺口 5 亿元。", "triggered", risk) == []
    assert any("商机预测覆盖不足" in p for p in semantics.lint("缺口 5 亿元。", "triggered", risk))
    assert any("一句话" in p for p in semantics.lint("商机预测覆盖不足。缺口 5 亿元。", "triggered", risk))
    assert any("仅在成立时输出" in p for p in semantics.lint("没有缺口。", "not_triggered", risk))
    assert semantics.lint("", "not_triggered", risk) == []
    cause = semantics.element_for("sales-shipment", "BR-C04", {"code": "RC04"})
    assert any("待核实" in p for p in semantics.lint("发货周期未取到。", "insufficient", cause))
    assert semantics.lint("发货周期超标杆待核实：发货平均周期未取到。", "insufficient", cause) == []


def test_every_builtin_template_is_one_sentence_by_the_terminology_spec():
    for ontology_id in ("opportunity-v3", "sales-shipment"):
        for code in store.configured(ontology_id):
            item = store.builtin(ontology_id, code)
            if not item or not isinstance(item.get("sample"), dict):
                continue
            outcome = engine.execute(item["script"], item["template"], item["sample"], ontology=ontology_id, code=code)
            assert outcome.semantic == [], (ontology_id, code, outcome.text, outcome.semantic)
            if outcome.status == "triggered" and outcome.text:
                assert outcome.text.startswith(outcome.element["name"] + "：")


def test_saving_a_template_that_breaks_the_terminology_spec_is_refused(data_dir):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from bi_agent.rule_engine.router import build_router
    app = FastAPI()
    app.include_router(build_router())
    client = TestClient(app)
    detail = client.get("/api/rule-engine/ontologies/sales-shipment/rules/BR-A06").json()
    assert detail["outputElements"][0]["code"] == "IS06" and detail["outputElements"][0]["requirements"]
    builtin = store.builtin("sales-shipment", "BR-A06")
    script = "def judge(ctx):" + chr(10) + "    return {'status': 'triggered', 'level': '中', 'vars': {'v': 1}}"
    refused = client.post("/api/rule-engine/ontologies/sales-shipment/rules/BR-A06",
                          json=dict(script=script, template="值 {{ v }}。"))
    assert refused.status_code == 422 and any("语义输出" in p for p in refused.json()["problems"])
    saved = client.post("/api/rule-engine/ontologies/sales-shipment/rules/BR-A06",
                        json=dict(script=builtin["script"], template=builtin["template"]))
    assert saved.status_code == 200 and saved.json()["ok"]
