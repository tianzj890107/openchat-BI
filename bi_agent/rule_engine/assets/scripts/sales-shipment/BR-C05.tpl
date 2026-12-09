{# 语义输出：根因一句话；成立时沿用本行根因名称，证据不足标记“待核实” #}
{% if status == 'insufficient' %}{{ elementName }}待核实：计划外发货金额为空，无法判断计划扰动。
{% elif status == 'triggered' %}{{ elementName }}：计划外发货金额 {{ fmt(s09, '亿元') }}。
{% else %}没有计划外发货金额。{% endif %}
