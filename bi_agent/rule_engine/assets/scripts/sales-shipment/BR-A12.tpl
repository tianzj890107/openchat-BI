{# 语义输出：问题一句话；沿用本行问题名称，仅在判定成立时输出 #}
{% if status == 'triggered' %}
{{ elementName }}：共 {{ count }} 家客户存在缺口，
{% for i, side in enumerate(sides) %}
{% if i %}；{% endif %}
{{ side['label'] }}口径 {{ side['count'] }} 家，目标 {{ side['target']|f2 }} {{ side['unit'] }}，
已签单 {{ side['progress']|f2 }} {{ side['unit'] }}，剩余预测 {{ side['forecast']|f2 }} {{ side['unit'] }}，
缺口合计 {{ side['gap']|f2 }} {{ side['unit'] }}
{% endfor %}
。
{% endif %}
