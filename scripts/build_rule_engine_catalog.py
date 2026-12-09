"""Snapshot the ontologies' 业务规则 pages for the rule engine.

The rule engine shows each ontology's 业务规则 sheet read-only and gives the
rule-writing Agent the whole ontology as context.  Customer images do not ship
the workbooks, so this script copies what the engine needs into versioned JSON
under ``bi_agent/rule_engine/assets/ontologies/``:

* ``rules``    – every row of 业务规则, all columns, in sheet order;
* ``context``  – every other sheet the Agent needs to understand the rules
  (objects, entities, dimensions, metrics, risks / problems, causes, advice,
  chains …).  Physical attribute lists, SQL text and run-record models are
  left out: they are large and the rule scripts read metric results, not SQL.

    python scripts/build_rule_engine_catalog.py
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import openpyxl

ROOT = Path(__file__).resolve().parents[1]
TARGET = ROOT / "bi_agent/rule_engine/assets/ontologies"
VERSION = "rule-engine-catalog-1"

ONTOLOGIES = [
    dict(id="opportunity-v3", name="亿纬锂能本体文件_1117（商机获取节点 V3）",
         workbook="docs/亿纬锂能/亿纬锂能本体文件_1117.xlsx",
         usedBy="驾驶舱 · 商机获取风险卡（bi_agent/cockpit/opportunity_v2.py）"),
    dict(id="sales-shipment", name="亿纬锂能_本体_销售额出货量共同问题分析_V4",
         workbook="docs/亿纬锂能/亿纬锂能_本体_销售额出货量共同问题分析_V4.xlsx",
         usedBy="驾驶舱 · 销售额／出货量共同问题分析卡（bi_agent/cockpit/sales_shipment.py）"),
    dict(id="global-360", name="亿纬锂能_流程360全局本体_v2.1元数据对齐版",
         workbook="docs/亿纬锂能/亿纬锂能_流程360全局本体_v2.1元数据对齐版.xlsx",
         usedBy="360 智能分析（bi_agent/analysis360）"),
]

RULE_SHEET = "业务规则"
# Large physical / SQL / run-model sheets the Agent does not need.
SKIP_SHEETS = {"业务属性", "业务属性映射", "指标SQL计算步骤", "分析运行记录模型", "SQL原文分片",
               "查询字段索引", "查询来源实体", "查询输出绑定"}
SKIP_COLUMN_WORDS = ("SQL", "CTE", "SHA-256", "筛选契约", "默认排序")
# Columns of 查询注册 that still help the Agent (what a query returns).
QUERY_COLUMNS = ("查询索引", "配置键／调用键", "查询类型", "结果指标", "结果维度", "使用状态", "口径说明")


def clean(value):
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value).strip()


def read_sheet(sheet, keep=None):
    rows = sheet.iter_rows(values_only=True)
    header = [clean(cell) for cell in next(rows, [])]
    columns = [(index, name) for index, name in enumerate(header) if name
               and (keep is None or name in keep)
               and (keep is not None or not any(word in name for word in SKIP_COLUMN_WORDS))]
    out = []
    for row in rows:
        if not any(clean(cell) for cell in row):
            continue
        out.append({name: clean(row[index]) if index < len(row) else "" for index, name in columns})
    return [name for _, name in columns], out


def build_one(spec):
    path = ROOT / spec["workbook"]
    workbook = openpyxl.load_workbook(path, read_only=True, data_only=True)
    if RULE_SHEET not in workbook.sheetnames:
        raise SystemExit(f"{spec['workbook']} 缺少「{RULE_SHEET}」页")
    rule_sheet = workbook[RULE_SHEET]
    header_row = next(rule_sheet.iter_rows(values_only=True))
    header = [clean(cell) for cell in header_row if clean(cell)]
    if "规则编码" not in header:
        raise SystemExit(f"{spec['workbook']} 的业务规则页缺少「规则编码」列")
    _, rows = read_sheet(rule_sheet, keep=set(header))
    rules, seen = [], set()
    for row in rows:
        code = row.get("规则编码", "")
        if not code:
            continue
        if code in seen:
            raise SystemExit(f"{spec['workbook']} 业务规则编码重复：{code}")
        seen.add(code)
        rules.append(dict(code=code, fields={name: row.get(name, "") for name in header}))

    context = []
    for name in workbook.sheetnames:
        if name in SKIP_SHEETS or name == RULE_SHEET:
            continue
        sheet = workbook[name]
        if name == "说明":
            lines = [" ".join(clean(cell) for cell in row if clean(cell))
                     for row in sheet.iter_rows(values_only=True)]
            context.append(dict(sheet=name, columns=[], rows=[], text="\n".join(line for line in lines if line)))
            continue
        columns, data = read_sheet(sheet, keep=set(QUERY_COLUMNS) if name == "查询注册" else None)
        context.append(dict(sheet=name, columns=columns, rows=data))
    return dict(
        version=VERSION, id=spec["id"], name=spec["name"], usedBy=spec["usedBy"],
        source=dict(file=spec["workbook"], sha256=hashlib.sha256(path.read_bytes()).hexdigest()),
        ruleColumns=header, rules=rules, context=context)


def main():
    TARGET.mkdir(parents=True, exist_ok=True)
    index = []
    for spec in ONTOLOGIES:
        catalog = build_one(spec)
        (TARGET / f"{spec['id']}.json").write_text(
            json.dumps(catalog, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        index.append(dict(id=spec["id"], name=spec["name"], usedBy=spec["usedBy"], file=f"{spec['id']}.json"))
        size = sum(len(json.dumps(item, ensure_ascii=False)) for item in catalog["context"])
        print(f"{spec['id']}: rules={len(catalog['rules'])} contextSheets={len(catalog['context'])} "
              f"contextChars={size}")
    (TARGET / "index.json").write_text(json.dumps(dict(version=VERSION, ontologies=index), ensure_ascii=False,
                                                  indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
