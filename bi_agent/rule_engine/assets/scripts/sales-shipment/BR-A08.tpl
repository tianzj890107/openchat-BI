{# 语义输出：问题一句话；沿用本行问题名称，仅在判定成立时输出 #}
{% if status == 'triggered' %}
{{ elementName }}：取消／变更订单电量 {{ fmt(o04, 'GWh') }}{% if share is not None %}，占订单接收电量 {{ share|pct }}{% endif %}。
{% endif %}
