{% if status == 'insufficient' %}实际或目标单位电量销售额无法计算
{% elif status == 'triggered' %}实际单位电量销售额 {{ r09|f3 }} 元/Wh，目标隐含 {{ r10|f3 }} 元/Wh，偏离 {{ deviation|pct }}。
{% else %}实际与目标单位电量销售额偏离 {{ deviation|pct }}，在阈值内。{% endif %}
