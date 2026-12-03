"""Platform element types are discovered dynamically, with a static fallback."""
from __future__ import annotations

import pytest

from bi_agent.ontology import remote
from bi_agent.ontology.remote import OntologyApiError, RemoteOntologyClient
from bi_agent.tools import remote_ontology_tools as tools


def make_client() -> RemoteOntologyClient:
    return RemoteOntologyClient("http://gw.example/ontology", "14")


def test_list_meta_elements_parses_and_caches(monkeypatch: pytest.MonkeyPatch) -> None:
    client = make_client()
    calls = []

    def fake_request(method, path, **kwargs):
        calls.append((method, path))
        return {"data": [
            {"code": "Risk", "name": "风险", "label": "风险", "graphObjectType": "Risk"},
            {"code": "Anomaly", "name": "异常", "graphObjectType": "Anomaly"},
        ]}

    monkeypatch.setattr(client, "_request", fake_request)
    first = client.list_meta_elements()
    second = client.list_meta_elements()
    assert [item["code"] for item in first] == ["Risk", "Anomaly"]
    assert second == first
    assert len(calls) == 1, "the meta-model catalog is cached for the TTL"


def test_dynamic_types_join_the_curated_candidates(monkeypatch: pytest.MonkeyPatch) -> None:
    client = make_client()
    monkeypatch.setattr(client, "list_meta_elements", lambda: [
        {"code": "Risk", "graphObjectType": "Risk"},
        {"code": "Anomaly", "graphObjectType": "Anomaly"},
        {"code": "BusinessObject", "graphObjectType": "BusinessObject"},
    ])
    types = tools.candidate_types(client)
    assert "Risk" in types and "Anomaly" in types
    assert types.count("BusinessObject") == 1


def test_new_types_are_actually_searched(monkeypatch: pytest.MonkeyPatch) -> None:
    client = make_client()
    monkeypatch.setattr(client, "list_meta_elements", lambda: [{"code": "Risk", "graphObjectType": "Risk"}])
    seen: list[str] = []

    def fake_search(client, type_name, query, limit):
        seen.append(type_name)
        return []

    monkeypatch.setattr(tools, "_search_type", fake_search)
    monkeypatch.setattr(tools, "_tree_name_search", lambda *args, **kwargs: [])
    found, degraded = tools._candidate_results(client, "商机覆盖风险")
    assert found == [] and degraded is False
    assert "Risk" in seen


def test_platform_catalog_failure_keeps_the_curated_list(monkeypatch: pytest.MonkeyPatch) -> None:
    client = make_client()

    def broken():
        raise OntologyApiError("HTTP 401 Authentication required", status=401)

    monkeypatch.setattr(client, "list_meta_elements", broken)
    types = tools.candidate_types(client)
    assert types == tools._CANDIDATE_TYPES


def test_dynamic_discovery_can_be_disabled(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ONTOLOGY_DYNAMIC_TYPES", "0")
    client = make_client()
    monkeypatch.setattr(client, "list_meta_elements", lambda: [{"code": "Risk"}])
    assert tools.candidate_types(client) == tools._CANDIDATE_TYPES
