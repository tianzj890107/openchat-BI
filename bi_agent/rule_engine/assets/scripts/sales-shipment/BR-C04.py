"""RC04：发货平均周期 S10 > 标杆 S11 成立。"""

def judge(ctx):
    s10, s11 = value(ctx, "S10"), value(ctx, "S11")
    if s10 is None or s11 is None:
        return {"status": "insufficient", "missing": missing_of(ctx, "S10", "S11")}
    return {"status": "triggered" if s10 > s11 else "not_triggered", "vars": {"s10": s10, "s11": s11}}


def value(ctx, code):
    return (ctx["values"].get(code) or {}).get("value")


def missing_of(ctx, *codes):
    return [code for code in codes if value(ctx, code) is None]
