"""IS01：R01 < B05 且 R02 < B05；等级按落后较多者的百分点（lagExtremePoints / lagHighPoints）。"""

def judge(ctx):
    p = ctx["params"]
    r01, r02, b05 = value(ctx, "R01"), value(ctx, "R02"), value(ctx, "B05")
    if r01 is None or r02 is None or b05 is None:
        return {"status": "insufficient", "missing": missing_of(ctx, "R01", "R02", "B05")}
    if r01 < b05 and r02 < b05:
        lag = max(b05 - r01, b05 - r02) * 100
        if lag >= p.get("lagExtremePoints", 15):
            level = "极高"
        elif lag >= p.get("lagHighPoints", 10):
            level = "高"
        else:
            level = "中"
        return {"status": "triggered", "level": level, "vars": {"r01": r01, "r02": r02, "b05": b05, "lag": lag}}
    return {"status": "not_triggered"}


def value(ctx, code):
    return (ctx["values"].get(code) or {}).get("value")


def missing_of(ctx, *codes):
    return [code for code in codes if value(ctx, code) is None]
