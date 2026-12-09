{# 语义输出：问题一句话；沿用本行问题名称，仅在判定成立时输出 #}
{% if status == 'triggered' %}
{{ elementName }}：
{% for i, side in enumerate(sides) %}
{% if i %}；{% endif %}
{{ side['label'] }}目标 {{ fixed(side['target'] or 0) }} {{ side['unit'] }}
{% if progressMonths %}，{{ progressMonths }}已签单 {{ side['progress']|f2 }} {{ side['unit'] }}{% endif %}
，{{ forecastMonths }}剩余预测 {{ side['forecast']|f2 }} {{ side['unit'] }}
，全年缺口 {{ side['gap']|f2 }} {{ side['unit'] }}
{% if side['rate'] is not None %}，缺口率 {{ fixed(side['rate'] * 100, 1) }}%{% endif %}
{% endfor %}
。
{% endif %}
