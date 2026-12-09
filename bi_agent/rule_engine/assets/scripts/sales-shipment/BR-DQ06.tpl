{% if status == 'triggered' %}
已发货金额 {{ fmt(s02, '亿元') }}，但计划外发货金额为空（日出货计划缺失或行匹配不唯一）。
{% endif %}
