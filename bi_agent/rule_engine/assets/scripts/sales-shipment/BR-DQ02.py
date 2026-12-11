"""DQ01：任一指标取数状态不是 ok 即成立；失败项含核心指标（params.core）为高。"""

def judge(ctx):
    failed = [(code, item) for code, item in ctx["results"].items() if item.get("status") != "ok"]
    if not failed:
        return {"status": "not_triggered"}
    core = set(str(ctx["params"].get("core", "")).split(","))
    names = []
    for code, item in failed:
        suffix = f"·{item.get('errorCode')}" if item.get("errorCode") else ""
        names.append(f"{code} {ctx['metricNames'].get(code, code)}（{item.get('status')}{suffix}）")
    return {"status": "triggered", "level": "高" if any(code in core for code, item in failed) else "中",
            "codes": [code for code, item in failed], "vars": {"names": names}}
