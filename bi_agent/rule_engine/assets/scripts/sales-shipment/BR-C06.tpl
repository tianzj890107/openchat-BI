{# 语义输出：根因一句话；成立时沿用本行根因名称，证据不足标记“待核实” #}
{% if status == 'insufficient' %}{{ elementName }}待核实：实际或目标单位电量销售额无法计算。
{% elif status == 'triggered' %}{{ elementName }}：实际单位电量销售额 {{ r09|f3 }} 元/Wh，目标隐含 {{ r10|f3 }} 元/Wh，偏离 {{ deviation|pct }}。
{% else %}实际与目标单位电量销售额偏离 {{ deviation|pct }}，在阈值内。{% endif %}
