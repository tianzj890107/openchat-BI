{# 语义输出：问题一句话；沿用本行问题名称，仅在判定成立时输出 #}
{% if status == 'triggered' %}
{{ elementName }}：在手订未发对剩余目标的覆盖率为 {{ '、'.join(item['name'] + ' ' + pct(item['coverage']) for item in short) }}
（剩余目标金额 {{ fmt(remainingAmount, '亿元') }}、电量 {{ fmt(remainingEnergy, 'GWh') }}）。
{% endif %}
