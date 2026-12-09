{% if status == 'triggered' %}
在手订未发对剩余目标的覆盖率：{{ '、'.join(item['name'] + ' ' + pct(item['coverage']) for item in short) }}
（剩余目标金额 {{ fmt(remainingAmount, '亿元') }}、电量 {{ fmt(remainingEnergy, 'GWh') }}）。
{% endif %}
