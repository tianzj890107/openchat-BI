"""TDD: the ontology client discovers repositories and route dialects itself.

Deployments must not need ONTOLOGY_REPOSITORY_ID pre-set, and gateways differ
in which analysis routes they expose (pdt: /agent/scriptQuery, demo2:
/api/v1/analysis/*), so the client picks a usable repository from the catalog
and falls back across route dialects instead of failing on the first 404.
"""

from __future__ import annotations

import os
from pathlib import Path
import sys
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from bi_agent.ontology.remote import OntologyApiError, RemoteOntologyClient  # noqa: E402
from bi_agent.web import app as web_app  # noqa: E402


CATALOG = [
    {"id": "3", "name": "旧库", "namespace": "", "dorisDatabase": "ontology_old"},
    {"id": "14", "name": "亿纬锂能开发本体库", "namespace": "ywln", "dorisDatabase": "ontology_ywln"},
    {"id": "17", "name": "测试库", "namespace": "problem_test", "dorisDatabase": "ontology_test"},
]


class RepositoryDiscoveryTests(unittest.TestCase):
    def make_client(self, repository_id: str = "") -> RemoteOntologyClient:
        return RemoteOntologyClient("http://gw.example/ontology", repository_id)

    def test_empty_repository_id_picks_the_first_bound_repository(self) -> None:
        client = self.make_client("")
        chosen = client.discover_repository(CATALOG)
        self.assertEqual(chosen["id"], "14")
        self.assertEqual(client.repository_id, "14")
        self.assertEqual(client.namespace, "ywln")

    def test_a_stale_configured_id_is_replaced_by_a_bound_repository(self) -> None:
        client = self.make_client("3")  # exists but has no namespace
        chosen = client.discover_repository(CATALOG)
        self.assertEqual(chosen["id"], "14")
        self.assertEqual(client.repository_id, "14")

    def test_a_usable_configured_id_is_kept(self) -> None:
        client = self.make_client("17")
        chosen = client.discover_repository(CATALOG)
        self.assertEqual(chosen["id"], "17")
        self.assertEqual(client.repository_id, "17")

    def test_no_bound_repository_returns_none(self) -> None:
        client = self.make_client("")
        self.assertIsNone(client.discover_repository([{"id": "3", "namespace": "", "dorisDatabase": ""}]))


class RouteFallbackTests(unittest.TestCase):
    def make_client(self) -> RemoteOntologyClient:
        return RemoteOntologyClient("http://gw.example/ontology", "14")

    def test_script_query_falls_back_to_the_pdt_legacy_route(self) -> None:
        client = self.make_client()
        seen: list[str] = []

        def fake_request(method, path, **kwargs):
            seen.append(path)
            if path in ("/api/v1/analysis/meta/query", "/agent/ontology/scriptQuery"):
                raise OntologyApiError("HTTP 404 from route", status=404)
            return {"data": {"result": {"columns": [{"identifierCode": "a"}], "rows": [{"a": 1}]}}}

        with mock.patch.object(client, "_request", side_effect=fake_request):
            result = client.script_query("sql", "SELECT 1")
            self.assertEqual(result["results"][0]["rows"], [{"a": 1}])
            # The discovered dialect is cached: a second call starts there.
            seen.clear()
            client.script_query("sql", "SELECT 2")
        self.assertEqual(seen[0], "/agent/scriptQuery")
        self.assertNotIn("/api/v1/analysis/meta/query", seen)

    def test_data_query_falls_back_to_the_legacy_doris_route(self) -> None:
        client = self.make_client()
        seen: list[str] = []

        def fake_request(method, path, **kwargs):
            seen.append(path)
            if path == "/api/v1/analysis/data/query":
                raise OntologyApiError("HTTP 404", status=404)
            return {"data": {"result": {"columns": [{"identifierCode": "n"}], "rows": [{"n": 2}]}}}

        with mock.patch.object(client, "_request", side_effect=fake_request):
            data = client.data_query({"sql": "SELECT 2"})
        self.assertEqual(seen[:2], ["/api/v1/analysis/data/query", "/agent/doris/query"])
        self.assertEqual(data["result"]["rows"], [{"n": 2}])

    def test_all_routes_missing_reports_the_attempted_paths(self) -> None:
        client = self.make_client()

        def fake_request(method, path, **kwargs):
            raise OntologyApiError("HTTP 404", status=404)

        with mock.patch.object(client, "_request", side_effect=fake_request):
            with self.assertRaises(OntologyApiError) as raised:
                client.data_query({"sql": "SELECT 1"})
        self.assertIn("/api/v1/analysis/data/query", str(raised.exception))
        self.assertIn("404", str(raised.exception))


class EnvironmentDiscoveryTests(unittest.TestCase):
    def test_public_url_supplies_the_gateway_base(self) -> None:
        with mock.patch.dict(os.environ, {
            "MCP_PUBLIC_BASE_URL": "http://pdt-dev.eimos.com/api/ontology-agentic-analytics",
        }, clear=True):
            self.assertEqual(
                web_app._discover_ontology_base_url(),
                "http://pdt-dev.eimos.com/api/gateway2/ontology",
            )
            self.assertEqual(
                web_app._discover_doris_api_url("http://pdt-dev.eimos.com/api/gateway2/ontology"),
                "http://pdt-dev.eimos.com/api/gateway2/ontology/agent/doris/query",
            )

    def test_explicit_env_still_wins(self) -> None:
        with mock.patch.dict(os.environ, {
            "ONTOLOGY_BASE_URL": "http://gw.example/ontology",
            "MCP_PUBLIC_BASE_URL": "http://pdt-dev.eimos.com/api/x",
        }, clear=True):
            self.assertEqual(web_app._discover_ontology_base_url(), "http://gw.example/ontology")

    def test_no_clue_returns_empty(self) -> None:
        with mock.patch.dict(os.environ, {}, clear=True):
            self.assertEqual(web_app._discover_ontology_base_url(), "")


if __name__ == "__main__":
    unittest.main()
