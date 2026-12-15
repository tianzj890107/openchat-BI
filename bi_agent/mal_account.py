"""Per-request MAL account, independent of login, session ownership and app credentials."""
from __future__ import annotations

import hmac
import os
import re
from contextlib import contextmanager
from contextvars import ContextVar, copy_context
from dataclasses import dataclass, field
from functools import wraps
from types import SimpleNamespace

HEADER = "X-User-Account"
NIGHTLY_ACCOUNT = "395"


def background_account() -> str:
    """Service account for server-owned background fetching.

    Only server-owned jobs (preheat, scheduler, boot catalog) may use this.
    It must never be used as a fallback for an interactive request that is
    missing its own X-User-Account.
    """
    configured = (os.getenv("MAL_BACKGROUND_ACCOUNT") or "").strip()
    return configured if re.fullmatch(r"[0-9]+", configured) else NIGHTLY_ACCOUNT


@dataclass
class _Scope:
    account: str
    caches: dict = field(default_factory=dict)


_scope: ContextVar[_Scope | None] = ContextVar("mal_scope", default=None)


def account() -> str:
    state = _scope.get()
    return state.account if state else ""


def cache_for(client):
    """Even a process-wide ontology client must not share user data across requests."""
    state = _scope.get()
    if state is None:
        return client
    if client not in state.caches:
        state.caches[client] = SimpleNamespace(
            _meta_elements_cache=None, _object_cache={}, _repository_page_cache={},
            _graph_neighborhood_cache={},
        )
    return state.caches[client]


@contextmanager
def account_scope(value: str):
    if value and not re.fullmatch(r"[0-9]+", value):
        raise ValueError("X-User-Account 必须为数字账号")
    token = _scope.set(_Scope(value))
    try:
        yield
    finally:
        _scope.reset(token)


def outgoing() -> dict[str, str]:
    # Boot-time discovery and standalone tools have no interactive principal.
    state = _scope.get()
    if state is None:
        return {}
    if not state.account:
        from fastapi import HTTPException
        raise HTTPException(400, "访问本体需要 X-User-Account")
    return {HEADER: state.account}


def with_context(fn):
    """Capture at submission, never at worker creation (workers are reused)."""
    context = copy_context()

    @wraps(fn)
    def run(*args, **kwargs):
        return context.run(fn, *args, **kwargs)
    return run


def check_headers(headers):
    """One trusted ingress contract for FastAPI and the standalone annual assistant."""
    from fastapi import HTTPException
    values = headers.getlist(HEADER)
    value = values[0] if values else ""
    if len(values) > 1 or (values and not re.fullmatch(r"[0-9]+", value)):
        raise HTTPException(400, "X-User-Account 只接受一个数字账号")
    secret = os.getenv("MAL_ACCOUNT_GATEWAY_SECRET", "")
    if value and secret and not hmac.compare_digest(
        secret.encode(), headers.get("X-MAL-Gateway-Key", "").encode()
    ):
        raise HTTPException(401, "请通过已登录的网关访问")
    return value


class AccountMiddleware:
    """Keep scope alive through ASGI streaming. Only the upstream gateway authenticates."""
    def __init__(self, app, remote_enabled):
        self.app = app
        self.remote_enabled = remote_enabled

    async def __call__(self, scope, receive, send):
        path = scope.get("path", "")
        if scope["type"] != "http" or not path.startswith("/api/") or scope["method"] == "OPTIONS":
            return await self.app(scope, receive, send)
        from starlette.datastructures import Headers
        from starlette.responses import JSONResponse
        from fastapi import HTTPException
        try:
            value = check_headers(Headers(scope=scope))
        except HTTPException as exc:
            return await JSONResponse({"detail": exc.detail}, exc.status_code)(scope, receive, send)
        interactive = path.startswith(("/api/analysis360/", "/api/ontology/", "/api/report/",
                                       "/api/experimental/", "/api/conversations", "/api/session/")) or path in {
            "/api/chat", "/api/choice", "/api/sources", "/api/roles", "/api/meta",
        }
        if not value and interactive and (self.remote_enabled() or os.getenv("MAL_ACCOUNT_GATEWAY_SECRET")):
            return await JSONResponse({"detail": "缺少 X-User-Account"}, 400)(scope, receive, send)
        with account_scope(value):
            await self.app(scope, receive, send)
