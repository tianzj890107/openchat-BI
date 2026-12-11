{# 语义输出：根因一句话；成立时沿用本行根因名称，证据不足标记“待核实” #}
{% if status == 'insufficient' %}{{ elementName }}待核实：发货平均周期或标杆未取到。
{% elif status == 'triggered' %}{{ elementName }}：发货平均周期 {{ fmt(s10, '天') }}，超过标杆 {{ fmt(s11, '天') }}。
{% else %}发货平均周期 {{ fmt(s10, '天') }}，未超过标杆 {{ fmt(s11, '天') }}。{% endif %}
