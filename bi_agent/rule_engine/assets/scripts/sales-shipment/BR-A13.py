"""IS13：OR13 / OR15 / OR17 任一严重超期商机数 > 0 成立；跨阶段按商机去重（BR-V09）。
覆盖阶段数 ≥ stagesHigh 为高；否则金额缺失或仅部分合计时等级待核实；金额 ≥ amountHigh 为高，其余为中。"""

def judge(ctx):
    p = ctx["params"]
    band_codes, severe_codes = ctx["constants"]["bandCodes"], ctx["constants"]["severeCodes"]
    bands = {code: ctx["values"].get(code) or {} for code in band_codes}
    if any(item.get("status") != "ok" for item in bands.values()) or not any(item.get("band") for item in bands.values()):
        return {"status": "insufficient", "missing": list(severe_codes)}
    hits = [code for code in severe_codes if bands[code].get("value")]
    if not hits:
        return {"status": "not_triggered", "codes": list(band_codes)}
    severe = bands[hits[0]].get("severe") or {}
    if severe:
        count, amount, energy = severe.get("count") or 0, severe.get("amount"), severe.get("energy")
        stages, complete = severe.get("stages") or len(hits), not severe.get("missingAmount")
        missing_amount, missing_energy = severe.get("missingAmount"), severe.get("missingEnergy")
    else:
        count = sum(bands[code]["value"] for code in hits)
        amount = total([bands[code].get("amount") for code in hits])
        energy = total([bands[code].get("energy") for code in hits])
        missing_amount = total([bands[code]["band"].get("missingAmount") for code in hits])
        missing_energy = total([bands[code]["band"].get("missingEnergy") for code in hits])
        stages, complete = len(hits), not missing_amount
    if stages >= p.get("stagesHigh", 2):
        level = "高"
    elif amount is None or not complete:
        level = ""
    else:
        level = "高" if amount >= p.get("amountHigh", 10) else "中"
    records = []
    for code in hits:
        band = bands[code]["band"]
        records.append({"id": f"ss:stage-band:{code}", "label": f"{band.get('stage') or code}阶段严重超期",
                        "value": band.get("count"), "unit": "条", "amount": band.get("amount"),
                        "quantity": band.get("energy")})
    return {"status": "triggered", "level": level, "codes": list(severe_codes), "records": records,
            "vars": {"count": count, "amount": amount, "energy": energy,
                     "missingAmount": missing_amount, "missingEnergy": missing_energy}}
