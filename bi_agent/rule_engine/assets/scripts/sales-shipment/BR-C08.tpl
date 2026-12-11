{# 语义输出：根因一句话；成立时沿用本行根因名称，证据不足标记“待核实” #}
{% if status == 'insufficient' %}{{ elementName }}待核实：发货办理状态未取到。
{% elif status == 'triggered' %}{{ elementName }}：{{ '、'.join(item['state'] + ' ' + fmt(item['value'], 'GWh') for item in overdue) }}。
{% else %}没有逾期未完成或逾期完成的发货办理电量。{% endif %}
