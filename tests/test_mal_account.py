"""Exercise real request boundaries with mocked downstream transports only."""
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from threading import Barrier
from unittest.mock import patch
import json

import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
from starlette.responses import StreamingResponse

from bi_agent import mal_account as mal
from bi_agent.cockpit.ap_gateway import APGateway
from scripts import publish_cockpit_components as nightly
from bi_agent.ontology.remote import RemoteOntologyClient
from bi_agent.tool_runtime import _DaemonToolPool
from bi_agent.tools import sql_tools
from bi_agent.web import app as web
from tests.test_cockpit_ap_gateway import config, QUERY, DATA, Opener
from tests.test_doris_dialect_fallback import not_found, ok


@pytest.fixture
def client(monkeypatch):
    monkeypatch.delenv("MAL_ACCOUNT_GATEWAY_SECRET", raising=False)
    app = FastAPI()
    app.add_middleware(mal.AccountMiddleware, remote_enabled=lambda: True)

    @app.get("/api/chat")
    def chat():
        def stream():
            yield mal.outgoing()[mal.HEADER]
        return StreamingResponse(stream())

    return TestClient(app)


@pytest.mark.parametrize("headers", [
    {}, {"X-User-Account": ""}, {"X-User-Account": "a1"}, {"X-User-Account": "-1"},
    {"X-User-Account": "1.0"}, [("X-User-Account", "101"), ("x-user-account", "102")],
])
def test_reject_missing_duplicate_invalid_and_no_query_override(client, headers):
    assert client.get("/api/chat?userAccount=395", headers=headers).status_code == 400


def test_gateway_proof_and_streaming(client, monkeypatch):
    headers = {"X-User-Account": "0012"}
    monkeypatch.setenv("MAL_ACCOUNT_GATEWAY_SECRET", "fixture-only")
    assert client.get("/api/chat", headers=headers).status_code == 401
    headers["X-MAL-Gateway-Key"] = "fixture-only"
    assert client.get("/api/chat", headers=headers).text == "0012"
    assert mal.outgoing() == {}


def test_two_users_one_client_separate_cache_tool_pool_and_session():
    from concurrent.futures import Future
    remote = RemoteOntologyClient("https://ontology.example", "8", app_id="app")
    pool = _DaemonToolPool(max_workers=2)
    barrier = Barrier(2)

    def opener(req, timeout):
        headers = {k.lower(): v for k, v in req.header_items()}
        assert headers["x-app-id"] == "app"
        barrier.wait(5)
        return BytesIO(json.dumps({"success": True, "data": [{"code": headers["x-user-account"]}]}).encode())

    def run(value):
        with mal.account_scope(value):
            done = Future()
            def work():
                try:
                    rows = remote.list_meta_elements()
                    assert remote.list_meta_elements() == rows
                    done.set_result((rows, web._session_key("same")))
                except Exception as error:
                    done.set_exception(error)
            pool.submit(work)
            return done.result(timeout=8)

    with patch("bi_agent.ontology.remote._ONTOLOGY_OPENER.open", side_effect=opener) as call:
        with ThreadPoolExecutor(2) as executor:
            a, b = executor.map(run, ("101", "102"))
    assert call.call_count == 2
    assert (a[0], b[0]) == ([{"code": "101"}], [{"code": "102"}])
    assert a[1] != b[1]
    with mal.account_scope(""), pytest.raises(HTTPException):
        remote.list_meta_elements()


def test_doris_dual_path():
    seen = []
    def open_request(req, timeout):
        seen.append(req.get_header("X-user-account"))
        if len(seen) == 1:
            raise not_found(req.full_url)
        return ok(req.full_url)
    conn = sql_tools.DorisHttpConn("http://gw.example/ontology/agent/doris/query", database="test")
    with mal.account_scope("102"), patch.object(sql_tools, "urlopen", side_effect=open_request):
        sql_tools._doris_query(conn, "SELECT 1")
    assert seen == ["102", "102"]


def test_ap_account_headers_and_nightly_reset(tmp_path):
    cfg = config(tmp_path)
    (tmp_path / "ap-headers.json").write_text('{"x-USER-Account":"999"}')
    opener = Opener({"success": True, "data": DATA})
    gateway = APGateway(cfg, opener)
    evidence = tmp_path / "fixture.json"
    evidence.write_text("{}")
    def capture(*args, **kwargs):
        gateway.query("analysis", QUERY)
        raise RuntimeError("simulated")
    with (
        mal.account_scope("102"),
        patch("sys.argv", ["publish", "--publish", "--evidence", str(evidence)]),
        patch.object(nightly.ComponentEvidence, "model_validate_json"),
        patch.object(nightly, "load_definitions"),
        patch.object(nightly, "_target"),
        patch.object(nightly, "publish_evidence", side_effect=capture),
    ):
        from bi_agent.cockpit.page_cache import transport_identity
        cache_key = transport_identity(cfg)
        first = cfg.identity()
        with pytest.raises(RuntimeError, match="simulated"):
            nightly.main()
        gateway.query("analysis", QUERY)
    with mal.account_scope("103"):
        assert first != cfg.identity()
        assert cache_key != transport_identity(cfg)
    assert [req.get_header("X-user-account") for req, _ in opener.calls] == ["395", "102"]
    with mal.account_scope(""), pytest.raises(HTTPException):
        gateway.query("analysis", QUERY)


def test_assistant_and_workbench_share_account_bridge():
    for render in (web._render_agentkit_assistant_index, web._render_workbench_agentkit_index,
                   web._render_workbench_index, web._render_workbench_legacy_index):
        assert render().count("/static/mal-account.js") == 1


@pytest.mark.parametrize("code", [401, 403, "403003", 4003])
def test_access_denial_stops_before_legacy_retry(code):
    from bi_agent.ontology.remote import OntologyApiError
    remote = RemoteOntologyClient("https://ontology.example", "8")
    response = BytesIO(json.dumps({"success": False, "code": code}).encode())
    with mal.account_scope("364"), patch("bi_agent.ontology.remote._ONTOLOGY_OPENER.open", return_value=response) as http:
        with pytest.raises(OntologyApiError) as error:
            remote._dual_request([("GET", "/current", {}), ("GET", "/legacy", {})])
        assert error.value.status in (401, 403)
        assert http.call_count == 1


def test_background_scheduler_uses_service_account(monkeypatch):
    from bi_agent.cockpit.refresh import RefreshScheduler
    seen = []
    scheduler = RefreshScheduler(manager=None, store=None)
    monkeypatch.setattr(scheduler, "_run_once", lambda now=None: seen.append(mal.account()) or 0)
    assert scheduler.run_once(now=1.0) == 0
    monkeypatch.setenv("MAL_BACKGROUND_ACCOUNT", "777")
    assert scheduler.run_once(now=2.0) == 0
    with mal.account_scope("364"):
        assert scheduler.run_once(now=3.0) == 0
    assert seen == ["395", "777", "364"]


def test_x360_client_carries_user_account_when_scoped():
    from bi_agent.x360.client import X360ProcessDefinitionClient
    client = X360ProcessDefinitionClient(base_url="https://x360.example", app_id="app")
    assert "X-User-Account" not in client._headers()
    with mal.account_scope("364"):
        headers = client._headers()
    assert headers["X-User-Account"] == "364"
    assert headers["X-App-Id"] == "app"
