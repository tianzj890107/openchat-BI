{# 语义输出：问题一句话；沿用本行问题名称，仅在判定成立时输出 #}
{% if status == 'triggered' %}
{{ elementName }}：{{ '；'.join(item['label'] + ' ' + pct(item['rate']) + '，按实绩 ÷ 目标复算为 ' + pct(item['recomputed']) for item in off) }}。
{% endif %}
