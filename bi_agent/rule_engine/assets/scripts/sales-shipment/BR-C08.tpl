{% if status == 'insufficient' %}发货办理状态未取到
{% elif status == 'triggered' %}{{ '、'.join(item['state'] + ' ' + fmt(item['value'], 'GWh') for item in overdue) }}。
{% else %}没有逾期未完成或逾期完成的发货办理电量。{% endif %}
