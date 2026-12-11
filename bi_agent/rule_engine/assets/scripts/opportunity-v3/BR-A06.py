"""RK06：只按 R08 明细中的“风险专用正缺口汇总”判断，任一口径正缺口客户数 > 0 成立。
有战略客户正缺口为高；客户等级未知时等级待核实（空）；其余为中。"""

def judge(ctx):
    summary = ctx.get("summary")
    if summary is None:
        return {"status": "insufficient", "missing": ["R08"]}
    gap_count = num(summary.get("任一口径正缺口客户数"))
    if not gap_count:
        return {"status": "not_triggered"}
    amount_side, energy_side = summary.get("金额口径") or {}, summary.get("电量口径") or {}
    strategic = (num(amount_side.get("战略客户数")) or 0) + (num(energy_side.get("战略客户数")) or 0)
    unknown = (num(amount_side.get("客户等级未知数")) or 0) + (num(energy_side.get("客户等级未知数")) or 0)
    sides = []
    for basis, side, unit in (("金额", amount_side, "亿元"), ("电量", energy_side, "GWh")):
        count = num(side.get("缺口客户数"))
        if not count:
            continue
        sides.append({"basis": basis, "unit": unit, "count": int(count),
                      "target": num(side.get("目标" + basis + "_" + unit)) or 0,
                      "progress": num(side.get("进度" + basis + "_" + unit)) or 0,
                      "forecast": num(side.get("剩余预测" + basis + "_" + unit)) or 0,
                      "gap": num(side.get("缺口" + basis + "_" + unit)) or 0})
    level = "高" if strategic else ("" if unknown else "中")
    return {"status": "triggered", "level": level, "codes": ["RK06", "R08", "C10", "R09"],
            "vars": {"count": int(gap_count), "sides": sides}}
