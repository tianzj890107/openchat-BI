"""IS04：S05 > 0 且 S08 ≥ share 成立；S08 ≥ highShare 为高。"""

def judge(ctx):
    p = ctx["params"]
    s05, s06, s08 = value(ctx, "S05"), value(ctx, "S06"), value(ctx, "S08")
    if s05 is None or s08 is None:
        return {"status": "insufficient", "missing": missing_of(ctx, "S05", "S08")}
    if s05 > 0 and s08 >= p.get("share", 0.2):
        return {"status": "triggered", "level": "高" if s08 >= p.get("highShare", 0.5) else "中",
                "vars": {"s05": s05, "s06": s06, "s08": s08}}
    return {"status": "not_triggered"}


def value(ctx, code):
    return (ctx["values"].get(code) or {}).get("value")


def missing_of(ctx, *codes):
    return [code for code in codes if value(ctx, code) is None]
