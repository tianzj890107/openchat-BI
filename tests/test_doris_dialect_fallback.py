"""TDD: Doris tool calls must work on gateways that expose only one dialect.

pdt exposes the legacy ``/agent/doris/query`` family differently from demo2's
``/api/v1/analysis/data/query``; a 404 from the configured route should fall
back to the other form instead of failing the whole tool call.
"""

from __future__ import annotations

import io
import json
from pathlib import Path
import sys
import unittest
from unittest import mock
from urllib.error import HTTPError

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from bi_agent.tools import sql_tools  # noqa: E402
from bi_agent.tools.sql_tools import DorisApiError, DorisHttpConn, _doris_query  # noqa: E402


class FakeResponse(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def not_found(url: str) -> HTTPError:
    body = json.dumps({"success": False, "code": "4004", "message": "请求资源不存在"}).encode()
    return HTTPError(url, 404, "Not Found", {}, io.BytesIO(body))


def ok(url: str, database: str = "ontology_ywln"):
    payload = {"success": True, "code": 200, "data": {"result": {
        "columns": [{"identifierCode": "customer"}],
        "rows": [{"customer": "宁德时代"}],
    }}}
    return FakeResponse(json.dumps(payload).encode())


class DorisDialectFallbackTests(unittest.TestCase):
    def test_legacy_url_falls_back_to_the_mal_route(self) -> None:
        conn = DorisHttpConn("http://gw.example/ontology/agent/doris/query", database="ontology_ywln")
        seen: list[str] = []

        def fake_urlopen(request, timeout=60):
            seen.append(request.full_url)
            if request.full_url.endswith("/agent/doris/query"):
                raise not_found(request.full_url)
            return ok(request.full_url)

        with mock.patch.object(sql_tools, "urlopen", side_effect=fake_urlopen):
            columns, rows = _doris_query(conn, "SELECT customer FROM opp")
        self.assertEqual(columns, ["customer"])
        self.assertEqual(rows, [("宁德时代",)])
        self.assertEqual(
            seen,
            ["http://gw.example/ontology/agent/doris/query",
             "http://gw.example/ontology/api/v1/analysis/data/query"],
        )
        self.assertTrue(conn.api_url.endswith("/api/v1/analysis/data/query"),
                        "the working dialect is remembered")

    def test_mal_url_falls_back_to_the_legacy_route(self) -> None:
        conn = DorisHttpConn("http://gw.example/ontology/api/v1/analysis/data/query", database="ontology_ywln")
        seen: list[str] = []

        def fake_urlopen(request, timeout=60):
            seen.append(request.full_url)
            if request.full_url.endswith("/api/v1/analysis/data/query"):
                raise not_found(request.full_url)
            return ok(request.full_url)

        with mock.patch.object(sql_tools, "urlopen", side_effect=fake_urlopen):
            _columns, rows = _doris_query(conn, "SELECT 1")
        self.assertEqual(rows, [("宁德时代",)])
        self.assertTrue(conn.api_url.endswith("/agent/doris/query"))

    def test_both_routes_missing_raises_without_leaking_the_host(self) -> None:
        conn = DorisHttpConn("http://gw.example/ontology/agent/doris/query", database="ontology_ywln")

        def fake_urlopen(request, timeout=60):
            raise not_found(request.full_url)

        with mock.patch.object(sql_tools, "urlopen", side_effect=fake_urlopen):
            with self.assertRaises(DorisApiError) as raised:
                _doris_query(conn, "SELECT 1")
        message = str(raised.exception)
        self.assertIn("404", message)
        self.assertNotIn("gw.example", message)


if __name__ == "__main__":
    unittest.main()
