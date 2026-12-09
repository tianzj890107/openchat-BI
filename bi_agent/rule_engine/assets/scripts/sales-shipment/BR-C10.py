"""RC10：随 DQ01 指标取数失败成立。"""

def judge(ctx):
    issue = ctx["issues"].get("DQ01") or {}
    triggered = issue.get("status") == "triggered"
    codes = issue.get("codes") if triggered else list(ctx["constants"]["coreMetrics"])
    return {"status": "triggered" if triggered else "not_triggered", "codes": codes,
            "vars": {"issueText": issue.get("description", "")}}
