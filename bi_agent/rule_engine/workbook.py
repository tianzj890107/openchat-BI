"""Template import / export: the 业务规则 page plus 执行脚本 and 输出模版.

Export writes one sheet named 业务规则 with every ontology column followed by
the two engine columns, filled with each rule's effective script and template.
Import reads the same layout (an ontology workbook with the two columns added
to its 业务规则 page also works): only 执行脚本 and 输出模版 are taken; the
ontology attributes stay read-only, and a row whose attributes differ from the
ontology is reported, not applied to the attributes.
"""
from __future__ import annotations

import io

import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill

from . import catalog, engine, store

SHEET = "业务规则"
SCRIPT_COLUMN = "执行脚本"
TEMPLATE_COLUMNS = ("输出模版", "输出模板")
MAX_BYTES = 20 * 1024 * 1024


class ImportRejected(ValueError):
    pass


def _clean(value):
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value)


def export(ontology_id: str) -> bytes:
    data = catalog.load(ontology_id)
    workbook = openpyxl.Workbook()
    sheet = workbook.active
    sheet.title = SHEET
    header = list(data["ruleColumns"]) + [SCRIPT_COLUMN, TEMPLATE_COLUMNS[0]]
    sheet.append(header)
    fill = PatternFill("solid", fgColor="FFF4E5")
    for index, name in enumerate(header, start=1):
        cell = sheet.cell(row=1, column=index)
        cell.font = Font(bold=True)
        if name in (SCRIPT_COLUMN, TEMPLATE_COLUMNS[0]):
            cell.fill = fill
    for rule in data["rules"]:
        item = store.get(ontology_id, rule["code"])
        sheet.append([rule["fields"].get(name, "") for name in data["ruleColumns"]]
                     + [item.get("script") or "", item.get("template") or ""])
    for column in sheet.columns:
        letter = column[0].column_letter
        sheet.column_dimensions[letter].width = 60 if column[0].value in (SCRIPT_COLUMN, TEMPLATE_COLUMNS[0]) else 22
        for cell in column[1:]:
            cell.alignment = Alignment(wrap_text=True, vertical="top")
    sheet.freeze_panes = "B2"
    notes = workbook.create_sheet("说明")
    for line in (
            f"本体：{data['name']}（{ontology_id}）",
            f"来源工作簿：{data['source']['file']}",
            "业务规则各列为本体只读属性，导入时不会修改；只导入「执行脚本」「输出模版」两列。",
            "执行脚本：受限 Python，定义 judge(ctx) 并返回 {'status': ..., 'level': ..., 'vars': {...}}。",
            "输出模版：{{ 表达式 }}、{% if %}…{% endif %}、{% for x in 列表 %}…{% endfor %}；换行与行首尾空白会被忽略。",
            "两列都为空的行会被跳过；只填一列时，另一列保留规则引擎中的现有内容。"):
        notes.append([line])
    notes.column_dimensions["A"].width = 110
    buffer = io.BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


def _read(content: bytes):
    if len(content) > MAX_BYTES:
        raise ImportRejected("文件超过 20MB")
    try:
        workbook = openpyxl.load_workbook(io.BytesIO(content), read_only=True, data_only=True)
    except Exception as exc:  # noqa: BLE001 — any unreadable upload
        raise ImportRejected(f"无法读取 Excel 文件：{type(exc).__name__}") from exc
    if SHEET not in workbook.sheetnames:
        raise ImportRejected(f"文件中没有「{SHEET}」页")
    rows = workbook[SHEET].iter_rows(values_only=True)
    header = [_clean(cell).strip() for cell in next(rows, [])]
    if "规则编码" not in header:
        raise ImportRejected("「业务规则」页缺少「规则编码」列")
    if SCRIPT_COLUMN not in header:
        raise ImportRejected("「业务规则」页缺少「执行脚本」列")
    template_column = next((name for name in TEMPLATE_COLUMNS if name in header), "")
    if not template_column:
        raise ImportRejected("「业务规则」页缺少「输出模版」列")
    out = []
    for number, row in enumerate(rows, start=2):
        values = {name: _clean(row[index]) if index < len(row) else "" for index, name in enumerate(header) if name}
        if not any(value.strip() for value in values.values()):
            continue
        out.append((number, values, template_column))
    return out


def preview(ontology_id: str, content: bytes) -> dict:
    """What an import would do, without saving."""
    data = catalog.load(ontology_id)
    result = dict(ontology=ontology_id, apply=[], skipped=[], errors=[], warnings=[])
    seen = set()
    for number, values, template_column in _read(content):
        code = values.get("规则编码", "").strip()
        script, tpl = values.get(SCRIPT_COLUMN, ""), values.get(template_column, "")
        if not code:
            result["errors"].append(dict(row=number, code="", message="缺少规则编码"))
            continue
        rule = data["byCode"].get(code)
        if rule is None:
            result["errors"].append(dict(row=number, code=code, message="本体中没有这条业务规则"))
            continue
        if code in seen:
            result["errors"].append(dict(row=number, code=code, message="规则编码重复，只取第一行"))
            continue
        seen.add(code)
        if not script.strip() and not tpl.strip():
            result["skipped"].append(dict(row=number, code=code, message="执行脚本和输出模版都为空"))
            continue
        changed = [name for name in data["ruleColumns"]
                   if name in values and values[name].strip() != rule["fields"].get(name, "").strip()]
        if changed:
            result["warnings"].append(dict(row=number, code=code,
                                           message="本体属性与当前本体不一致，已忽略（只读）：" + "、".join(changed)))
        current = store.get(ontology_id, code)
        # An empty cell keeps what the rule already has.
        script = script if script.strip() else current.get("script") or ""
        tpl = tpl if tpl.strip() else current.get("template") or ""
        problems = engine.check(script, tpl, require_script=False)
        if problems:
            result["errors"].append(dict(row=number, code=code, message="；".join(problems)))
            continue
        unchanged = current.get("script") == script and (current.get("template") or "") == tpl
        result["apply"].append(dict(row=number, code=code, name=rule["fields"].get("规则名称", ""),
                                    unchanged=unchanged, script=script, template=tpl))
    return result


def apply(ontology_id: str, content: bytes, *, author: str = "") -> dict:
    """Import every valid row; rows with errors are reported and left as they were."""
    result = preview(ontology_id, content)
    saved = []
    for item in result["apply"]:
        if item["unchanged"]:
            continue
        store.save(ontology_id, item["code"], script=item["script"], template=item["template"], origin="import",
                   author=author, note=f"模版导入（第 {item['row']} 行）")
        saved.append(item["code"])
    for item in result["apply"]:
        item.pop("script", None)
        item.pop("template", None)
    result["saved"] = saved
    return result
