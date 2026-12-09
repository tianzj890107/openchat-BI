{# 语义输出：根因一句话；成立时沿用本行根因名称，证据不足标记“待核实” #}
{% if status == 'insufficient' %}{{ elementName }}待核实：商机阶段周期分档未取到。
{% elif status == 'triggered' %}{{ elementName }}：{{ issueText.split('：', 1)[-1] }}
{% else %}商机推进各阶段没有严重超期。{% endif %}
