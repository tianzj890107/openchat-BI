{# 语义输出：根因一句话；成立时沿用本行根因名称，证据不足标记“待核实” #}
{% if parts %}{{ elementName }}：{{ '；'.join(p.rstrip('。') for p in parts) }}。{% else %}达成率复算与订未发结构均一致。{% endif %}
