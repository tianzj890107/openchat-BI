{# 语义输出：问题一句话；沿用本行问题名称，仅在判定成立时输出 #}
{% if status == 'triggered' %}
{{ elementName }}：超期订未发金额 {{ fmt(s05, '亿元') }}
{% if s06 is not None %}、电量 {{ fmt(s06, 'GWh') }}{% endif %}
，占订未发金额 {{ s08|pct }}。
{% endif %}
