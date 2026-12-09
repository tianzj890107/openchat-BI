{# 语义输出：问题一句话；沿用本行问题名称，仅在判定成立时输出 #}
{% if status == 'triggered' %}
{{ elementName }}：{{ count }} 条商机出现严重超期，
{{ volume_phrase('金额', amount, '亿元', count, missingAmount) }}，
{{ volume_phrase('电量', energy, 'GWh', count, missingEnergy) }}。
{% endif %}
