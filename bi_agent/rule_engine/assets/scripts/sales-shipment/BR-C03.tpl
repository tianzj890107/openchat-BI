{% if status == 'triggered' %}超期订未发金额 {{ fmt(s05, '亿元') }}，{{ orders }} 张订单已超期，最长 {{ fmt(longest, '天') }}。
{% elif status == 'insufficient' and 'S05' in missing %}超期订未发金额未取到
{% elif status == 'insufficient' %}有超期订未发金额，但逐单超期天数未取到
{% else %}没有超期订未发金额。{% endif %}
