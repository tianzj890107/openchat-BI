{% if status == 'triggered' %}
销售额达成率 {{ r01|pct }}、出货量达成率 {{ r02|pct }}，相差 {{ gap|f1 }} 个百分点，{{ faster }}进度更快。
{% endif %}
