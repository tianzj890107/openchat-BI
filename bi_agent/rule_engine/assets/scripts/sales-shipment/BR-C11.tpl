{# 语义输出：根因一句话；成立时沿用本行根因名称，证据不足标记“待核实” #}
{% if parts %}{{ elementName }}：{{ '；'.join(p.rstrip('。') for p in parts) }}。{% else %}未发现结果为空或单侧缺失的源数据。{% endif %}
