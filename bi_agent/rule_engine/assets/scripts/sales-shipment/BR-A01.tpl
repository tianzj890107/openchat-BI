{% if status == 'triggered' %}
销售额达成率 {{ r01|pct }}、出货量达成率 {{ r02|pct }}，均低于时间进度 {{ b05|pct }}，最多落后 {{ lag|f1 }} 个百分点。
{% endif %}
