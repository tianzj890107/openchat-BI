"""RC06：|R09 − R10| ÷ R10 ≥ deviation 成立（实际与目标隐含的单位电量销售额）。"""

def judge(ctx):
    r09, r10 = value(ctx, "R09"), value(ctx, "R10")
    if r09 is None or not r10:
        return {"status": "insufficient", "missing": missing_of(ctx, "B01", "B02", "B03", "B04")}
    deviation = abs(r09 - r10) / r10
    triggered = deviation >= ctx["params"].get("deviation", 0.1)
    return {"status": "triggered" if triggered else "not_triggered",
            "vars": {"r09": r09, "r10": r10, "deviation": deviation}}


def value(ctx, code):
    return (ctx["values"].get(code) or {}).get("value")


def missing_of(ctx, *codes):
    return [code for code in codes if value(ctx, code) is None]
