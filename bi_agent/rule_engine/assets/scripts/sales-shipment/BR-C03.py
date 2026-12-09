"""RC03：S05 > 0 且 S12 存在超期天数 > 0 的订单成立；列出超期最长的 10 张订单。"""

def judge(ctx):
    s05 = value(ctx, "S05")
    s12 = ctx["values"].get("S12") or {}
    if s05 is None:
        return {"status": "insufficient", "missing": ["S05"]}
    if s05 > 0 and (s12.get("count") or 0) > 0:
        top = sorted([group for group in s12.get("groups") or [] if group["value"]],
                     key=lambda group: -group["value"])[:10]
        records = []
        for group in top:
            order_no = group["dims"].get("D049") or "未知订单"
            records.append({"id": f"ss:order:{order_no}", "label": f"超期订单 {order_no}", "value": group["value"],
                            "unit": "天", "customer": group["dims"].get("D006", ""), "due": group["dims"].get("D050", "")})
        return {"status": "triggered", "records": records,
                "vars": {"s05": s05, "orders": s12.get("count"), "longest": s12.get("value")}}
    if s05 > 0:
        return {"status": "insufficient", "missing": ["S12"]}
    return {"status": "not_triggered"}


def value(ctx, code):
    return (ctx["values"].get(code) or {}).get("value")


def missing_of(ctx, *codes):
    return [code for code in codes if value(ctx, code) is None]
