"""Risk questions follow the 360 risk SOP: ontology → rules → evidence → causes."""
from __future__ import annotations

import unittest
from pathlib import Path

from bi_agent.tools import analysis_policy as policy

ROOT = Path(__file__).resolve().parents[1]
SEMANTIC = "Ontology-SemanticQuery"
METRIC = "Ontology-MetricQuery"
FACT = "Ontology-FactQuery"
ASK = "AskUser"


class RiskAnalysisPolicyTests(unittest.TestCase):
    def test_risk_question_routes_to_ontology_then_evidence(self) -> None:
        decision = policy.build_cognitive_policy_decision(
            "本期商机覆盖风险最高的三个客户是谁，依据是什么？",
            [SEMANTIC, METRIC, FACT, ASK],
        )
        self.assertTrue(decision["wants_risk"])
        self.assertEqual(decision["mode"], policy.MODE_DIAGNOSTIC_ANALYSIS)
        self.assertEqual(decision["reason_code"], "RISK_ANALYSIS_REQUEST")
        self.assertTrue(decision["evidence_required"])
        self.assertIn(SEMANTIC, decision["required_tools"])
        self.assertIn(METRIC, decision["required_tools"])
        self.assertEqual(decision["next_step"], policy.NEXT_QUERY_ONTOLOGY)

    def test_plain_fact_question_is_not_risk(self) -> None:
        decision = policy.build_cognitive_policy_decision(
            "查询本月采购金额是多少", [SEMANTIC, METRIC, FACT, ASK],
        )
        self.assertFalse(decision["wants_risk"])
        self.assertEqual(decision["mode"], policy.MODE_FACT_QUERY)

    def test_risk_with_action_keeps_risk_route(self) -> None:
        decision = policy.build_cognitive_policy_decision(
            "商机覆盖风险怎么改善", [SEMANTIC, METRIC, ASK],
        )
        self.assertTrue(decision["wants_risk"])
        self.assertEqual(decision["reason_code"], "RISK_ANALYSIS_REQUEST")
        self.assertTrue(decision["evidence_required"])

    def test_risk_route_degrades_without_tools(self) -> None:
        decision = policy.build_cognitive_policy_decision(
            "本期商机风险", [ASK],
        )
        self.assertTrue(decision["wants_risk"])
        self.assertEqual(decision["mode"], policy.MODE_CAPABILITY_LIMITATION)

    def test_generic_agent_and_skill_carry_the_risk_sop(self) -> None:
        agent = (ROOT / ".claude/agents/bi-analyst.md").read_text(encoding="utf-8")
        skill = (ROOT / "ontology-analytics-skill/references/01-sop.md").read_text(encoding="utf-8")
        for text in (agent, skill):
            self.assertIn("风险问句的专用路径", text)
            self.assertIn("Risk", text)
            self.assertIn("Ontology-MetricQuery", text)
            self.assertIn("证据", text)


if __name__ == "__main__":
    unittest.main()
