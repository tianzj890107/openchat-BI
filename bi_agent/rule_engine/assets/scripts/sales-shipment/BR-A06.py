"""IS06：O03 < below 成立；< highBelow 为高。"""

def judge(ctx):
    p = ctx["params"]
    o03 = value(ctx, "O03")
    if o03 is None:
        return {"status": "insufficient", "missing": ["O03"]}
    below = p.get("below", 0.8)
    if o03 < below:
        return {"status": "triggered", "level": "高" if o03 < p.get("highBelow", 0.6) else "中",
                "vars": {"o03": o03, "below": below}}
    return {"status": "not_triggered"}


def value(ctx, code):
    return (ctx["values"].get(code) or {}).get("value")


def missing_of(ctx, *codes):
    return [code for code in codes if value(ctx, code) is None]
