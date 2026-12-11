"""RC08：S13 中逾期未完成或逾期完成的发货办理电量 > 0 成立。"""

def judge(ctx):
    handling = ctx["constants"]["overdueHandling"]
    s13 = ctx["values"].get("S13") or {}
    if s13.get("status") != "ok":
        return {"status": "insufficient", "missing": ["S13"]}
    overdue = []
    for group in s13.get("groups") or []:
        state = group["dims"].get("D024", "")
        if (state in handling or state in handling.values()) and group["value"] and group["value"] > 0:
            overdue.append({"state": handling.get(state, state), "value": group["value"]})
    return {"status": "triggered" if overdue else "not_triggered", "vars": {"overdue": overdue}}
