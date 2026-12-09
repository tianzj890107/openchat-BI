"""规则引擎：本体业务规则的执行脚本与输出模版.

* ``catalog``  – read-only 业务规则 pages and the Agent's ontology context;
* ``store``    – the editable execution scripts / output templates;
* ``engine``   – runs a rule (sandboxed script + template);
* ``workbook`` – template import / export (业务规则 + 执行脚本 + 输出模版);
* ``agent``    – the rule-writing Agent's tools;
* ``router``   – ``/api/rule-engine`` and the ``/rule-engine`` page.
"""
from .engine import Outcome, RuleNotConfigured, execute, run
from .sandbox import ScriptError

__all__ = ["Outcome", "RuleNotConfigured", "ScriptError", "execute", "run"]
