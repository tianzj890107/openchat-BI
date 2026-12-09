{% if status == 'insufficient' %}商机阶段周期分档未取到
{% elif status == 'triggered' %}{{ issueText }}
{% else %}商机推进各阶段没有严重超期。{% endif %}
