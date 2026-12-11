"""DQ02：核心指标取数成功但结果为空即成立（高）。"""

def judge(ctx):
    core = ctx["constants"]["coreMetrics"]
    empty = [code for code in core
             if (ctx["results"].get(code) or {}).get("status") == "ok" and value(ctx, code) is None]
    if not empty:
        return {"status": "not_triggered"}
    return {"status": "triggered", "level": "高", "codes": empty,
            "vars": {"names": [f"{code} {ctx['metricNames'].get(code, code)}" for code in empty]}}


def value(ctx, code):
    return (ctx["values"].get(code) or {}).get("value")


def missing_of(ctx, *codes):
    return [code for code in codes if value(ctx, code) is None]
