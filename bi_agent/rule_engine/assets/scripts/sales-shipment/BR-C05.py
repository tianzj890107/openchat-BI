"""RC05：计划外发货金额 S09 > 0 成立。"""

def judge(ctx):
    s09 = value(ctx, "S09")
    if s09 is None:
        return {"status": "insufficient", "missing": ["S09"]}
    return {"status": "triggered" if s09 > 0 else "not_triggered", "vars": {"s09": s09}}


def value(ctx, code):
    return (ctx["values"].get(code) or {}).get("value")


def missing_of(ctx, *codes):
    return [code for code in codes if value(ctx, code) is None]
