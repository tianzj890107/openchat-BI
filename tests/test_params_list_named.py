"""OpenCypher paramsList must bind named parameters, not positional lists."""
from bi_agent.ontology.remote import RemoteOntologyClient


def test_script_query_forwards_named_params(monkeypatch):
    client = RemoteOntologyClient("http://gw", "8")
    sent = {}

    def fake_fallback(kind, specs):
        sent.update(specs[0][2]["body"]["analysisConfig"])
        return {"data": {"result": {"rows": []}}}

    monkeypatch.setattr(client, "_request_fallback", fake_fallback)
    client.script_query("opencypher", "MATCH (n) WHERE n.code = $code RETURN n", [{"code": "BO0005"}])
    assert sent["paramsList"] == [{"code": "BO0005"}]
    assert sent["paramsList"] != [["code", "BO0005"]]


def test_graph_fallback_binds_named_code_and_codes(monkeypatch):
    client = RemoteOntologyClient("http://gw", "8")
    calls = []

    monkeypatch.setattr(client, "find_related", lambda *a, **k: {"objects": []})
    monkeypatch.setattr(client, "list_objects", lambda *a, **k: [{"code": "BO0005"}])

    def fake_script(language, script, params_list=None):
        calls.append((language, params_list))
        return {"results": [{"rows": []}]}

    monkeypatch.setattr(client, "script_query", fake_script)
    client.graph_neighborhood("BusinessObject", "BO0005", depth=2)
    assert calls[0][1] == [{"code": "BO0005"}]
    assert all(isinstance(item, dict) for _, params in calls for item in (params or []) if item is not None)
