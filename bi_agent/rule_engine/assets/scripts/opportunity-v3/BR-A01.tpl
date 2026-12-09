{% for side in sides %}
{{ side['label'] }}目标 {{ side['target']|f2 }} {{ side['unit'] }}
{% if progressMonths %}，{{ progressMonths }}已签单 {{ side['progress']|f2 }} {{ side['unit'] }}{% endif %}
，{{ forecastMonths }}剩余预测 {{ side['forecast']|f2 }} {{ side['unit'] }}
，全年缺口 {{ side['gap']|f2 }} {{ side['unit'] }}
{% if side['rate'] is not None %}，缺口率 {{ fixed(side['rate'] * 100, 1) }}%{% endif %}
。
{% endfor %}
