{% if status == 'triggered' %}
取消／变更订单电量 {{ fmt(o04, 'GWh') }}{% if share is not None %}，占订单接收电量 {{ share|pct }}{% endif %}。
{% endif %}
