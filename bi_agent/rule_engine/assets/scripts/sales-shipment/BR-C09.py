"""RC09：取消／变更订单电量 O04 > 0 成立。"""

def judge(ctx):
    o04 = value(ctx, "O04")
    if o04 is None:
        return {"status": "insufficient", "missing": ["O04"]}
    return {"status": "triggered" if o04 > 0 else "not_triggered", "vars": {"o04": o04}}


def value(ctx, code):
    return (ctx["values"].get(code) or {}).get("value")


def missing_of(ctx, *codes):
    return [code for code in codes if value(ctx, code) is None]
