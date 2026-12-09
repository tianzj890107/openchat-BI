{# 语义输出：根因一句话；成立时沿用本行根因名称，证据不足标记“待核实” #}
{% if status == 'triggered' %}{{ elementName }}：超期订未发金额 {{ fmt(s05, '亿元') }}，{{ orders }} 张订单已超期，最长 {{ fmt(longest, '天') }}。
{% elif status == 'insufficient' and 'S05' in missing %}{{ elementName }}待核实：超期订未发金额未取到。
{% elif status == 'insufficient' %}{{ elementName }}待核实：有超期订未发金额，但逐单超期天数未取到。
{% else %}没有超期订未发金额。{% endif %}
