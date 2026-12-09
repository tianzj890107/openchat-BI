{# 语义输出：风险「商机推进超期，影响签单」一句话；仅在成立时输出 #}
{% if status == 'triggered' %}
{{ elementName }}：{{ count }} 条商机出现严重超期，
{{ volume_phrase('金额', amount, '亿元', count, missingAmount) }}，
{{ volume_phrase('电量', energy, 'GWh', count, missingEnergy) }}。
{% endif %}
