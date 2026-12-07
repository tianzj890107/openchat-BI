"""MetricCalculation resolves an authoritative code before name search."""
from bi_agent.tools import remote_ontology_tools as tools


class FakeClient:
    def __init__(self):
        self.codes = []
        self.queries = []

    def data_query(self, analysis, common):
        self.queries.append(analysis)
        return {"result": {"rows": [{"B02": {"value": 123.45}}]}}

    def find_by_code(self, type_name, code):
        self.codes.append((type_name, code))
        return [{
            "code": "B02",
            "label": "商机总预测金额",
            "description": "CRM 商机预测汇总",
            "businessFormula": "已历月份取订单，当月及以后取预测",
            "aggregateType": "sum",
        }]


def test_metric_calculation_accepts_a_code(monkeypatch):
    client = FakeClient()
    monkeypatch.setattr(tools, "_metric_dimensions", lambda client, code: ([], "remote"))
    text = tools._make_metric(client)({"metric": "B02"}, ".")
    assert client.codes == [("Indicator", "B02")]
    assert "No metric matches" not in text
    assert "商机总预测金额" in text
    assert "B02" in text
    assert client.queries == [{"indicators": [{"identifierCode": "B02", "alias": "商机总预测金额"}], "dimensions": []}]
    assert "123.45" in text
