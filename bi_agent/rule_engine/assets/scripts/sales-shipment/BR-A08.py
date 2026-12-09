"""IS08：O04 > 0 成立；占订单接收电量 O01 ≥ highShare 为高。"""

def judge(ctx):
    p = ctx["params"]
    o04, o01 = value(ctx, "O04"), value(ctx, "O01")
    if o04 is None:
        return {"status": "insufficient", "missing": ["O04"]}
    if o04 > 0:
        share = o04 / o01 if o01 else None
        high = share is not None and share >= p.get("highShare", 0.05)
        return {"status": "triggered", "level": "高" if high else "中", "vars": {"o04": o04, "share": share}}
    return {"status": "not_triggered"}


def value(ctx, code):
    return (ctx["values"].get(code) or {}).get("value")


def missing_of(ctx, *codes):
    return [code for code in codes if value(ctx, code) is None]
