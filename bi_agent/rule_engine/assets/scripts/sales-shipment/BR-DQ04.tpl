{% if status == 'triggered' %}
{{ '；'.join(item['label'] + ' ' + pct(item['rate']) + '，按实绩 ÷ 目标复算为 ' + pct(item['recomputed']) for item in off) }}。
{% endif %}
