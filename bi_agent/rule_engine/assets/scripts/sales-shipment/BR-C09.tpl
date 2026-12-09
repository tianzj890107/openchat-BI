{% if status == 'insufficient' %}取消／变更订单电量未取到
{% elif status == 'triggered' %}取消／变更订单电量 {{ fmt(o04, 'GWh') }}。
{% else %}没有取消或变更订单。{% endif %}
