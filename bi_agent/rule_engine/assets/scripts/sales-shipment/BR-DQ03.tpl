{# 语义输出：问题一句话；沿用本行问题名称，仅在判定成立时输出 #}
{% if status == 'triggered' %}
{{ elementName }}：取数成功但结果为空的指标有 {{ '、'.join(names) }}。
{% endif %}
