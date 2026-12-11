{# 语义输出：根因一句话；成立时沿用本行根因名称，证据不足标记“待核实” #}
{% if status == 'triggered' %}{{ elementName }}：{{ issueText.split('：', 1)[-1] }}{% else %}全部调用SQL取数成功。{% endif %}
