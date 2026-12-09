{% if status == 'triggered' %}
{{ count }} 条商机出现严重超期，
{{ volume_phrase('金额', amount, '亿元', count, missingAmount) }}，
{{ volume_phrase('电量', energy, 'GWh', count, missingEnergy) }}。
{% endif %}
