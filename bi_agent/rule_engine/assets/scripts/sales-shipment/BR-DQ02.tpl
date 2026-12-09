{% if status == 'triggered' %}
{{ len(names) }} 项指标取数未成功：{{ '、'.join(names[:8]) }}{% if len(names) > 8 %}等。{% else %}。{% endif %}
{% endif %}
