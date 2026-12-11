"""RC11：DQ02 或 DQ05 成立即成立，原因取两者的问题描述。"""

def judge(ctx):
    parts = [ctx["issues"][code]["description"] for code in ("DQ02", "DQ05")
             if (ctx["issues"].get(code) or {}).get("status") == "triggered"]
    return {"status": "triggered" if parts else "not_triggered", "vars": {"parts": parts}}
