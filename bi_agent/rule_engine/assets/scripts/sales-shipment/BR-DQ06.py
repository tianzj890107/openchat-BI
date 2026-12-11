"""DQ05：已发货金额 S02 > 0、S09 取数成功但为空即成立（中）；S02 ≤ 0 不适用。"""

def judge(ctx):
    s02 = value(ctx, "S02")
    if s02 is None:
        return {"status": "insufficient", "missing": ["S02"]}
    if s02 <= 0:
        return {"status": "not_applicable"}
    if (ctx["results"].get("S09") or {}).get("status") == "ok" and value(ctx, "S09") is None:
        return {"status": "triggered", "level": "中", "vars": {"s02": s02}}
    return {"status": "not_triggered"}


def value(ctx, code):
    return (ctx["values"].get(code) or {}).get("value")


def missing_of(ctx, *codes):
    return [code for code in codes if value(ctx, code) is None]
