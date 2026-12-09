"""IS05：C09 金额或电量覆盖率 < 1 成立；最低覆盖率 < highBelow 为高；剩余目标均 ≤ 0 不适用。"""

def judge(ctx):
    p = ctx["params"]
    c09 = ctx["values"].get("C09") or {}
    gaps = [("金额", c09.get("amount"), c09.get("remainingAmount")),
            ("电量", c09.get("energy"), c09.get("remainingEnergy"))]
    short = [{"name": name, "coverage": cov} for name, cov, rest in gaps if cov is not None and cov < 1]
    if short:
        worst = min(item["coverage"] for item in short)
        return {"status": "triggered", "level": "高" if worst < p.get("highBelow", 0.5) else "中",
                "vars": {"short": short, "remainingAmount": c09.get("remainingAmount"),
                         "remainingEnergy": c09.get("remainingEnergy")}}
    if all(rest is not None and rest <= 0 for name, cov, rest in gaps):
        return {"status": "not_applicable"}
    if all(cov is None for name, cov, rest in gaps):
        return {"status": "insufficient", "missing": missing_of(ctx, "S03", "S04", "B01", "B02", "B03", "B04")}
    return {"status": "not_triggered"}


def value(ctx, code):
    return (ctx["values"].get(code) or {}).get("value")


def missing_of(ctx, *codes):
    return [code for code in codes if value(ctx, code) is None]
