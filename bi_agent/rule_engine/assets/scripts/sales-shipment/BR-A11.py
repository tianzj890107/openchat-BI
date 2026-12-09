"""IS11：缺口 ＝ 目标 −（进度 ＋ 预测）> 0，金额、电量分别判断；等级按缺口率（gapRateHigh / gapRateMedium）。"""

def judge(ctx):
    p = ctx["params"]
    month = ctx["measured"]["month"]
    cov = (ctx["values"].get("OR01") or {}).get("coverage") or {}
    sides = []
    for label, unit, key in (("金额", "亿元", "amount"), ("电量", "GWh", "energy")):
        gap, target, rate = num(cov.get("gap_" + key)), num(cov.get("target_" + key)), num(cov.get("gap_rate_" + key))
        if rate is None and gap is not None and target:
            rate = gap / target
        sides.append({"label": label, "unit": unit, "gap": gap, "target": target, "rate": rate,
                      "progress": num(cov.get("progress_" + key)) or 0,
                      "forecast": num(cov.get("forecast_" + key)) or 0})
    hit = [side for side in sides if side["gap"] is not None and side["gap"] > 0]
    if hit:
        rates = [side["rate"] for side in hit if side["rate"] is not None]
        rate = max(rates) if rates else None
        if rate is None:
            level = ""
        elif rate >= p.get("gapRateHigh", 0.1):
            level = "高"
        elif rate >= p.get("gapRateMedium", 0.05):
            level = "中"
        else:
            level = "低"
        return {"status": "triggered", "level": level, "codes": ["OR01"],
                "vars": {"sides": hit, "progressMonths": month_span(1, month - 1),
                         "forecastMonths": month_span(month, 12)}}
    if not cov or all(side["gap"] is None for side in sides):
        return {"status": "insufficient", "missing": ["OR01"]}
    return {"status": "not_triggered"}
