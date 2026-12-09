"""IS12：只按 OR08 的“风险专用正缺口汇总”判断；有战略客户缺口为高，客户等级未知时等级待核实，其余为中。"""

def judge(ctx):
    entry = ctx["values"].get("OR08") or {}
    summary = entry.get("summary")
    count = entry.get("value")
    if entry.get("status") != "ok" or summary is None:
        return {"status": "insufficient", "missing": ["OR08"]}
    if not count:
        return {"status": "not_triggered"}
    amount_side, energy_side = summary.get("金额口径") or {}, summary.get("电量口径") or {}
    strategic = (num(amount_side.get("战略客户数")) or 0) + (num(energy_side.get("战略客户数")) or 0)
    unknown = (num(amount_side.get("客户等级未知数")) or 0) + (num(energy_side.get("客户等级未知数")) or 0)
    sides = []
    for label, side, unit in (("金额", amount_side, "亿元"), ("电量", energy_side, "GWh")):
        side_count = num(side.get("缺口客户数"))
        if not side_count:
            continue
        sides.append({"label": label, "unit": unit, "count": int(side_count),
                      "target": num(side.get("目标" + label + "_" + unit)) or 0,
                      "progress": num(side.get("进度" + label + "_" + unit)) or 0,
                      "forecast": num(side.get("剩余预测" + label + "_" + unit)) or 0,
                      "gap": num(side.get("缺口" + label + "_" + unit)) or 0})
    customers = sorted(entry.get("customers") or [], key=lambda row: -(num(row.get("gap_amount")) or 0))
    records = []
    for item in [row for row in customers if (num(row.get("gap_amount")) or 0) > 0][:8]:
        records.append({"id": f"ss:customer-gap:{item['account_id']}",
                        "label": f"客户预测缺口 {text(item.get('account_name')) or item['account_id']}",
                        "value": num(item.get("gap_amount")), "unit": "亿元"})
    level = "高" if strategic else ("" if unknown else "中")
    return {"status": "triggered", "level": level, "codes": ["OR08"], "records": records,
            "vars": {"count": int(count), "sides": sides}}
