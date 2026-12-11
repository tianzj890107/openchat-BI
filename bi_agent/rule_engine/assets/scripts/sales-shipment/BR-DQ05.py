"""DQ04：|S05 + S07 − S04| ÷ S04 > tolerance 即成立（中）；S04 ≤ 0 不适用。"""

def judge(ctx):
    s04, s05, s07 = value(ctx, "S04"), value(ctx, "S05"), value(ctx, "S07")
    if s04 is None or s05 is None or s07 is None:
        return {"status": "insufficient", "missing": missing_of(ctx, "S04", "S05", "S07")}
    if s04 <= 0:
        return {"status": "not_applicable"}
    gap = abs(s05 + s07 - s04) / s04
    if gap > ctx["params"].get("tolerance", 0.05):
        return {"status": "triggered", "level": "中",
                "vars": {"s04": s04, "s05": s05, "s07": s07, "gap": gap}}
    return {"status": "not_triggered"}


def value(ctx, code):
    return (ctx["values"].get(code) or {}).get("value")


def missing_of(ctx, *codes):
    return [code for code in codes if value(ctx, code) is None]
