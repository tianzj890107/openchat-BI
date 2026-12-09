{% if status == 'insufficient' %}计划外发货金额为空，无法判断计划扰动
{% elif status == 'triggered' %}计划外发货金额 {{ fmt(s09, '亿元') }}。
{% else %}没有计划外发货金额。{% endif %}
