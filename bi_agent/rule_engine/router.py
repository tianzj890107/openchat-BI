"""``/api/rule-engine``: rules (read-only attributes), scripts, templates, tests, import / export."""
from __future__ import annotations

import re
from typing import Any, Optional
from urllib.parse import quote

from fastapi import APIRouter, File, HTTPException, Query, UploadFile
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel

from . import agent, catalog, engine, semantics, store, workbook
from .sandbox import ScriptError

# Who executes each ontology's rules at runtime (shown on the page).
RUNTIME = {
    "opportunity-v3": "驾驶舱「商机获取」风险卡按风险的「异常判定规则」调用：RK01 → BR-A01、RK06 → BR-A06、RK11 → BR-A11。",
    "sales-shipment": "驾驶舱「销售额／出货量共同问题分析」卡按每个问题的「判定规则」调用（IS01～IS13、DQ01～DQ05）；"
                      "根因在其「根因成立规则」配置了执行脚本时调用，其余根因由模型分析。",
    "global-360": "暂无运行时调用方：360 智能分析目前由 Agent 依据规则文字判定。这里的脚本可以编写、测试和导出，"
                  "接入 360 分析需要单独开发。",
}
_RULE_COLUMNS = ("异常判定规则", "判定规则", "根因成立规则", "业务规则")
_CODE_SPLIT = re.compile(r"[\s、,，;；/（）()]+")


class SavePayload(BaseModel):
    script: str = ""
    template: str = ""
    note: str = ""
    origin: str = "manual"
    author: str = ""


class TestPayload(BaseModel):
    script: Optional[str] = None
    template: Optional[str] = None
    ctx: Optional[dict] = None


def _ontology(ontology_id: str) -> dict:
    try:
        return catalog.load(ontology_id)
    except catalog.CatalogUnavailable as exc:
        raise HTTPException(404, str(exc)) from exc


def _rule(ontology_id: str, code: str) -> dict:
    rule = catalog.rule(ontology_id, code)
    if rule is None:
        raise HTTPException(404, f"本体 {ontology_id} 中没有业务规则 {code}")
    return rule


def _references(ontology_id: str, code: str) -> list[dict]:
    """Ontology elements whose rule column names this rule (risks, problems, causes, metrics)."""
    found = []
    for item in catalog.load(ontology_id)["context"]:
        if item["sheet"] not in ("风险", "问题", "根因", "指标"):
            continue
        key = item["columns"][0] if item["columns"] else ""
        name_key = item["columns"][1] if len(item["columns"]) > 1 else ""
        for row in item["rows"]:
            for column in _RULE_COLUMNS:
                if column in row and code in _CODE_SPLIT.split(row.get(column) or ""):
                    found.append(dict(sheet=item["sheet"], code=row.get(key, ""), name=row.get(name_key, ""),
                                      column=column))
                    break
    return found


def _summary(ontology_id: str, rule: dict, configured: set) -> dict:
    fields = rule["fields"]
    item = store.get(ontology_id, rule["code"]) if rule["code"] in configured else {}
    return dict(code=rule["code"], name=fields.get("规则名称", ""), category=fields.get("规则类别", ""),
                hasScript=bool((item.get("script") or "").strip()),
                hasTemplate=bool((item.get("template") or "").strip()),
                origin=item.get("origin") or "", updatedAt=item.get("updatedAt") or "")


def build_router() -> APIRouter:
    router = APIRouter(prefix="/api/rule-engine", tags=["rule-engine"])

    @router.get("/ontologies")
    def ontologies() -> JSONResponse:
        out = []
        for entry in catalog.index():
            data = _ontology(entry["id"])
            configured = store.configured(entry["id"])
            scripted = sum(1 for code in configured if (store.get(entry["id"], code).get("script") or "").strip())
            out.append(dict(id=entry["id"], name=entry["name"], usedBy=entry["usedBy"],
                            runtime=RUNTIME.get(entry["id"], ""), source=data["source"],
                            rules=len(data["rules"]), scripted=scripted))
        return JSONResponse(dict(ontologies=out, storage=str(store.data_dir()) if store.is_configured() else ""))

    @router.get("/contract")
    def contract() -> JSONResponse:
        return JSONResponse(dict(markdown=agent.contract_text()))

    @router.get("/ontologies/{ontology_id}/rules")
    def rules(ontology_id: str) -> JSONResponse:
        data = _ontology(ontology_id)
        configured = store.configured(ontology_id)
        return JSONResponse(dict(ontology=ontology_id, columns=data["ruleColumns"],
                                 rules=[_summary(ontology_id, rule, configured) for rule in data["rules"]]))

    @router.get("/ontologies/{ontology_id}/rules/{code}")
    def rule(ontology_id: str, code: str) -> JSONResponse:
        data = _ontology(ontology_id)
        rule = _rule(ontology_id, code)
        item = store.get(ontology_id, code)
        sample, source = agent.sample_for(ontology_id, code)
        builtin = store.builtin(ontology_id, code)
        return JSONResponse(dict(
            ontology=ontology_id, code=code, columns=data["ruleColumns"], attributes=rule["fields"],
            script=item.get("script") or "", template=item.get("template") or "",
            origin=item.get("origin") or "", originLabel=store.ORIGINS.get(item.get("origin") or "", "未配置"),
            updatedAt=item.get("updatedAt") or "", updatedBy=item.get("updatedBy") or "", note=item.get("note") or "",
            hasBuiltin=builtin is not None, migratedFrom=(builtin or {}).get("migratedFrom", ""),
            references=_references(ontology_id, code), runtime=RUNTIME.get(ontology_id, ""),
            outputElements=[dict(item, requirements=semantics.requirements(item))
                            for item in semantics.elements(ontology_id, code)],
            sample=sample, sampleSource=source))

    @router.post("/ontologies/{ontology_id}/rules/{code}")
    def save(ontology_id: str, code: str, payload: SavePayload) -> JSONResponse:
        _rule(ontology_id, code)
        if payload.origin not in ("manual", "agent"):
            raise HTTPException(400, "origin 只能是 manual 或 agent")
        if not store.is_configured():
            raise HTTPException(503, "规则引擎存储目录未配置")
        problems = engine.check(payload.script, payload.template, require_script=False)
        if problems:
            return JSONResponse(dict(ok=False, problems=problems), status_code=422)
        warnings = []
        if payload.script.strip() and payload.template.strip():
            # The semantic output is checked on the rule's test input: the
            # sentence must follow its element's 术语规范.
            tested = agent.Toolkit(ontology_id, code).test(dict(code=code, script=payload.script,
                                                                 template=payload.template))
            if tested.get("status") == "ok" and not tested.get("semanticOk"):
                return JSONResponse(dict(ok=False, problems=[f"语义输出：{p}" for p in tested["semanticProblems"]]),
                                    status_code=422)
            if tested.get("status") == "error":
                warnings.append(f"在测试输入上运行失败（未阻止保存）：{tested.get('message')}")
        item = store.save(ontology_id, code, script=payload.script, template=payload.template,
                          origin=payload.origin, author=payload.author[:60], note=payload.note[:500])
        return JSONResponse(dict(ok=True, origin=item.get("origin"), updatedAt=item.get("updatedAt"),
                                 warnings=warnings))

    @router.post("/ontologies/{ontology_id}/rules/{code}/restore-builtin")
    def restore(ontology_id: str, code: str) -> JSONResponse:
        _rule(ontology_id, code)
        builtin = store.builtin(ontology_id, code)
        if builtin is None:
            raise HTTPException(404, "该规则没有内置版本")
        if not store.is_configured():
            raise HTTPException(503, "规则引擎存储目录未配置")
        store.save(ontology_id, code, script=builtin["script"], template=builtin["template"], origin="manual",
                   note="恢复为内置（迁移自代码）版本")
        return JSONResponse(dict(ok=True))

    @router.post("/ontologies/{ontology_id}/rules/{code}/test")
    def test(ontology_id: str, code: str, payload: TestPayload) -> JSONResponse:
        _rule(ontology_id, code)
        toolkit = agent.Toolkit(ontology_id, code)
        return JSONResponse(toolkit.test(dict(code=code, script=payload.script, template=payload.template,
                                              ctx=payload.ctx)))

    @router.post("/check")
    def check(payload: SavePayload) -> JSONResponse:
        return JSONResponse(dict(problems=engine.check(payload.script, payload.template, require_script=False)))

    @router.get("/ontologies/{ontology_id}/rules/{code}/history")
    def history(ontology_id: str, code: str) -> JSONResponse:
        _rule(ontology_id, code)
        return JSONResponse(dict(history=store.history(ontology_id, code)))

    @router.get("/ontologies/{ontology_id}/template.xlsx")
    def export(ontology_id: str) -> Response:
        _ontology(ontology_id)
        name = f"业务规则_执行脚本模版_{ontology_id}.xlsx"
        return Response(workbook.export(ontology_id),
                        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(name)}"})

    @router.post("/ontologies/{ontology_id}/import")
    async def import_template(ontology_id: str, file: UploadFile = File(...),
                              dry_run: bool = Query(False), author: str = Query("")) -> JSONResponse:
        _ontology(ontology_id)
        content = await file.read()
        try:
            if dry_run:
                result: Any = workbook.preview(ontology_id, content)
                for item in result["apply"]:
                    item.pop("script", None)
                    item.pop("template", None)
            else:
                if not store.is_configured():
                    raise HTTPException(503, "规则引擎存储目录未配置")
                result = workbook.apply(ontology_id, content, author=author[:60])
        except workbook.ImportRejected as exc:
            raise HTTPException(400, str(exc)) from exc
        except ScriptError as exc:
            raise HTTPException(400, str(exc)) from exc
        return JSONResponse(result)

    return router
