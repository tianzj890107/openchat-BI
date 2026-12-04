"""Remote ontology tools use platform APIs only: opencypher relations, no SQL."""
from bi_agent.ontology.remote import OntologyApiError, RemoteOntologyClient
from bi_agent.ontology.store import OntologyStore
from bi_agent.tools import build_source_executors
from bi_agent.tools import remote_ontology_tools as tools


def make_client() -> RemoteOntologyClient:
    return RemoteOntologyClient("http://gw.example/ontology", "26")


def test_relation_graph_uses_the_platform_opencypher_api(monkeypatch):
    client = make_client()
    calls = []

    def fake_request(method, path, **kwargs):
        calls.append((method, path, kwargs))
        return {"data": {"result": {"rows": [
            {"sourceCode": "B01", "relationType": "USES", "relationProperties": {"weight": 1},
             "targetCode": "LE02"},
        ]}}}

    monkeypatch.setattr(client, "_request", fake_request)
    rows = client.relation_graph(["B01"])
    assert rows[0]["targetCode"] == "LE02"
    method, path, kwargs = calls[0]
    assert (method, path) == ("POST", "/api/v1/analysis/meta/query")
    config = kwargs["body"]["analysisConfig"]
    assert config["language"] == "opencypher"
    assert "$codes" in config["sql"]
    assert config["paramsList"] == [{"codes": ["B01"]}]


def test_relation_tool_renders_cypher_rows(monkeypatch):
    client = make_client()
    monkeypatch.setattr(client, "relation_graph", lambda codes: [
        {"sourceCode": "B01", "relationType": "USES", "relationProperties": {}, "targetCode": "LE02"},
    ])
    executor = tools._make_related(client)
    text = executor({"entity": "B01"}, ".")
    assert "B01 -[USES]-> LE02" in text
    assert "关系数: 1" in text


def test_remote_mode_allows_fact_query_sql_again():
    client = make_client()
    executors = build_source_executors(OntologyStore(), "dataset/databases/placeholder.db", remote_ontology=client)
    message = executors["Ontology-FactQuery"]({"sql": "SELECT 1"}, ".")
    assert "禁止手写 SQL" not in message


def test_remote_data_query_can_fall_back_to_the_legacy_sql_route(monkeypatch):
    client = make_client()
    paths = []

    def fake_request(method, path, **kwargs):
        paths.append(path)
        if path == "/api/v1/analysis/data/query":
            raise OntologyApiError("HTTP 404 from new route", status=404)
        return {"data": {"result": {"rows": [{"x": 1}]}}}

    monkeypatch.setattr(client, "_request", fake_request)
    data = client.data_query({"indicators": [{"identifierCode": "B02"}], "dimensions": []})
    assert paths == ["/api/v1/analysis/data/query", "/agent/doris/query"]
    assert data["result"]["rows"] == [{"x": 1}]
