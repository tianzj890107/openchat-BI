"""DQ03：R01 与 B02 ÷ B01、R02 与 B04 ÷ B03 的差超过 tolerance 即成立（中）。"""

def judge(ctx):
    tolerance = ctx["params"].get("tolerance", 0.01)
    pairs = [("R01", "B02", "B01", "销售额达成率"), ("R02", "B04", "B03", "出货量达成率")]
    checks = []
    for rate_code, part_code, whole_code, label in pairs:
        rate, part, whole = value(ctx, rate_code), value(ctx, part_code), value(ctx, whole_code)
        if rate is not None and part is not None and whole:
            checks.append({"label": label, "rate": rate, "recomputed": part / whole})
    off = [item for item in checks if abs(item["rate"] - item["recomputed"]) > tolerance]
    if off:
        return {"status": "triggered", "level": "中", "vars": {"off": off}}
    if checks:
        return {"status": "not_triggered"}
    return {"status": "insufficient", "missing": missing_of(ctx, "R01", "B01", "B02", "R02", "B03", "B04")}


def value(ctx, code):
    return (ctx["values"].get(code) or {}).get("value")


def missing_of(ctx, *codes):
    return [code for code in codes if value(ctx, code) is None]
