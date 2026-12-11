"""RC12：DQ03 或 DQ04 成立即成立，原因取两者的问题描述。"""

def judge(ctx):
    parts = [ctx["issues"][code]["description"] for code in ("DQ03", "DQ04")
             if (ctx["issues"].get(code) or {}).get("status") == "triggered"]
    return {"status": "triggered" if parts else "not_triggered", "vars": {"parts": parts}}
