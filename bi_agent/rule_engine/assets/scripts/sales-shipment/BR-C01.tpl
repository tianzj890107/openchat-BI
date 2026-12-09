{% if status == 'insufficient' %}商机预测缺口未取到
{% elif status == 'triggered' %}{{ issueText }}
{% else %}商机预测（进度＋预测）已覆盖年度目标。{% endif %}
