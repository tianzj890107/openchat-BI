{% if status == 'triggered' %}
超期订未发金额 {{ fmt(s05, '亿元') }}
{% if s06 is not None %}、电量 {{ fmt(s06, 'GWh') }}{% endif %}
，占订未发金额 {{ s08|pct }}。
{% endif %}
