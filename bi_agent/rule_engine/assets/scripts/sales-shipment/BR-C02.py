"""RC02：随 IS13 商机推进超期成立。"""

def judge(ctx):
    severe = list(ctx["constants"]["severeCodes"])
    issue = ctx["issues"].get("IS13") or {}
    if issue.get("status") == "insufficient":
        return {"status": "insufficient", "missing": severe}
    if issue.get("status") == "triggered":
        return {"status": "triggered", "codes": severe, "vars": {"issueText": issue.get("description", "")}}
    return {"status": "not_triggered", "codes": severe}
