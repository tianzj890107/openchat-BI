"""IS03：|R03| ≥ gapPoints 个百分点成立；≥ highGapPoints 为高。"""

def judge(ctx):
    p = ctx["params"]
    r03 = value(ctx, "R03")
    if r03 is None:
        return {"status": "insufficient", "missing": missing_of(ctx, "R01", "R02")}
    gap = abs(r03)
    if gap >= p.get("gapPoints", 10):
        return {"status": "triggered", "level": "高" if gap >= p.get("highGapPoints", 20) else "中",
                "vars": {"r01": value(ctx, "R01"), "r02": value(ctx, "R02"), "gap": gap,
                         "faster": "销售额" if r03 > 0 else "出货量"}}
    return {"status": "not_triggered"}


def value(ctx, code):
    return (ctx["values"].get(code) or {}).get("value")


def missing_of(ctx, *codes):
    return [code for code in codes if value(ctx, code) is None]
