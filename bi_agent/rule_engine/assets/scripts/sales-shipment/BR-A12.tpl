{% if status == 'triggered' %}
共 {{ count }} 家客户存在缺口。
{% for side in sides %}
{{ side['label'] }}口径 {{ side['count'] }} 家，目标 {{ side['target']|f2 }} {{ side['unit'] }}，
已签单 {{ side['progress']|f2 }} {{ side['unit'] }}，剩余预测 {{ side['forecast']|f2 }} {{ side['unit'] }}，
缺口合计 {{ side['gap']|f2 }} {{ side['unit'] }}。
{% endfor %}
{% endif %}
