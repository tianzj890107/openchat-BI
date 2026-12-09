{# 语义输出：问题一句话；沿用本行问题名称，仅在判定成立时输出 #}
{% if status == 'triggered' %}
{{ elementName }}：{{ len(names) }} 项指标取数未成功（{{ '、'.join(names[:8]) }}{% if len(names) > 8 %}等{% endif %}）。
{% endif %}
