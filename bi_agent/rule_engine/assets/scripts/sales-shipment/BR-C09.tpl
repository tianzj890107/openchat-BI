{# 语义输出：根因一句话；成立时沿用本行根因名称，证据不足标记“待核实” #}
{% if status == 'insufficient' %}{{ elementName }}待核实：取消／变更订单电量未取到。
{% elif status == 'triggered' %}{{ elementName }}：取消／变更订单电量 {{ fmt(o04, 'GWh') }}。
{% else %}没有取消或变更订单。{% endif %}
