"""RK11：R13、R15、R17 任一严重超期商机数 > 0 成立；跨阶段按商机去重（BR-V09）。
覆盖阶段数 ≥ thresholds.stageBandStagesHigh 为高；否则金额缺失或仅部分合计时等级待核实（空）；
金额 ≥ stageBandAmountHigh 为高，其余为中。"""

def judge(ctx):
    hits = ctx["severeHits"]
    if not hits:
        return {"status": "not_triggered"}
    severe = ctx.get("severeTotal") or {}
    bands = ctx["bands"]
    if severe:
        count, amount, energy = severe.get("count") or 0, severe.get("amount"), severe.get("energy")
        stages = severe.get("stages") or len(hits)
        missing_amount, missing_energy = severe.get("missingAmount"), severe.get("missingEnergy")
        complete = not missing_amount
    else:
        count = sum(bands[code]["count"] for code in hits)
        amount = total([bands[code].get("amount") for code in hits])
        energy = total([bands[code].get("energy") for code in hits])
        missing_amount = total([bands[code].get("missingAmount") for code in hits])
        missing_energy = total([bands[code].get("missingEnergy") for code in hits])
        stages, complete = len(hits), not missing_amount
    stages_high = ctx["thresholds"].get("stageBandStagesHigh")
    amount_high = ctx["thresholds"].get("stageBandAmountHigh")
    if stages_high is not None and stages >= stages_high:
        level = "高"
    elif amount is None or not complete:
        level = ""
    else:
        level = "高" if amount_high is not None and amount >= amount_high else "中"
    return {"status": "triggered", "level": level,
            "vars": {"count": count, "amount": amount, "energy": energy, "stages": stages,
                     "missingAmount": missing_amount, "missingEnergy": missing_energy}}
