{# 语义输出：问题一句话；沿用本行问题名称，仅在判定成立时输出 #}
{% if status == 'triggered' %}
{{ elementName }}：订单履约率 {{ o03|pct }}，低于 {{ below|pct }}。
{% endif %}
