{% if status == 'insufficient' %}发货平均周期或标杆未取到
{% elif status == 'triggered' %}发货平均周期 {{ fmt(s10, '天') }}，超过标杆 {{ fmt(s11, '天') }}。
{% else %}发货平均周期 {{ fmt(s10, '天') }}，未超过标杆 {{ fmt(s11, '天') }}。{% endif %}
