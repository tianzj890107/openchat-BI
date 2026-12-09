{% if status == 'triggered' %}
超期订未发 {{ fmt(s05, '亿元') }} ＋ 正常订未发 {{ fmt(s07, '亿元') }} ＝ {{ fmt(s05 + s07, '亿元') }}，
与未发货金额 {{ fmt(s04, '亿元') }} 相差 {{ gap|pct }}。
{% endif %}
