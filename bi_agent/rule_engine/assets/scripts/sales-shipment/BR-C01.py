"""RC01：随 IS11 商机预测覆盖不足成立；IS11 数据不足时本根因也数据不足。"""

def judge(ctx):
    issue = ctx["issues"].get("IS11") or {}
    if issue.get("status") == "insufficient":
        return {"status": "insufficient", "missing": ["OR01"]}
    if issue.get("status") == "triggered":
        return {"status": "triggered", "vars": {"issueText": issue.get("description", "")}}
    return {"status": "not_triggered"}
