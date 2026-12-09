"""RK01：缺口 ＝ 目标 −（进度 ＋ 预测）> 0 成立，金额、电量分别判断。
等级取成立一侧的最大缺口率：≥ thresholds.gapRateHigh 高；≥ gapRateMedium 中；其余低。"""

def judge(ctx):
    thresholds = ctx["thresholds"]
    gap, cover, target = ctx["gap"], ctx["coverage"], ctx["target"]
    amount_hit = gap.get("amount") is not None and gap["amount"] > 0
    energy_hit = gap.get("energy") is not None and gap["energy"] > 0
    if not amount_hit and not energy_hit:
        if gap.get("amount") is None and gap.get("energy") is None:
            return {"status": "insufficient", "missing": ["R01"]}
        return {"status": "not_triggered"}
    rates = [rate for rate in (gap.get("rateAmount") if amount_hit else None,
                               gap.get("rateEnergy") if energy_hit else None) if rate is not None]
    rate = max(rates) if rates else 0
    if rate >= thresholds["gapRateHigh"]:
        level = "高"
    elif rate >= thresholds["gapRateMedium"]:
        level = "中"
    else:
        level = "低"
    sides = []
    if amount_hit:
        sides.append({"label": "金额", "unit": "亿元", "target": target.get("amount"),
                      "progress": cover.get("progress_amount"), "forecast": cover.get("forecast_amount"),
                      "gap": gap["amount"], "rate": gap.get("rateAmount")})
    if energy_hit:
        sides.append({"label": "电量", "unit": "GWh", "target": target.get("energy"),
                      "progress": cover.get("progress_energy"), "forecast": cover.get("forecast_energy"),
                      "gap": gap["energy"], "rate": gap.get("rateEnergy")})
    month = ctx["measured"]["month"]
    return {"status": "triggered", "level": level, "codes": ["RK01", "R01", "B01", "R03"],
            "vars": {"sides": sides, "rate": rate, "progressMonths": month_span(1, month - 1),
                     "forecastMonths": month_span(month, 12)}}
