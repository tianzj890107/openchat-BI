"""Failed platform calls keep a request id for matching platform logs."""
import io
from email.message import Message
from urllib.error import HTTPError

from bi_agent.ontology import remote


def test_http_error_is_recorded_with_request_id(monkeypatch):
    headers = Message()
    headers["X-Request-Id"] = "trace-123"
    body = io.BytesIO(b'{"success":false,"code":500,"msg":"system busy"}')

    def fail(*args, **kwargs):
        raise HTTPError("http://gw/x", 500, "server error", headers, body)

    monkeypatch.setattr(remote._ONTOLOGY_OPENER, "open", fail)
    client = remote.RemoteOntologyClient("http://gw", "8", app_id="app")
    try:
        client._request("POST", "/api/v1/analysis/meta/query", body={"x": 1})
    except remote.OntologyApiError:
        pass
    else:
        raise AssertionError("expected OntologyApiError")
    recorded = remote.recent_errors()
    assert recorded[-1]["status"] == 500
    assert recorded[-1]["repository"] == "8"
    assert recorded[-1]["request_id"] == "trace-123"
    assert recorded[-1]["path"] == "/api/v1/analysis/meta/query"
