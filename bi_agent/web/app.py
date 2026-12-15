"""FastAPI app exposing the BI agent as a web chat with a live inspector panel."""

from __future__ import annotations

import json
import logging
import os
from bi_agent import mal_account
import re
import socket
import threading
import time
import uuid
from datetime import datetime
from html import escape
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request as UpstreamRequest
from urllib.request import urlopen
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Callable, List, Literal, Optional

from fastapi import FastAPI, File, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field
from starlette.concurrency import run_in_threadpool
from starlette.middleware.gzip import GZipMiddleware

from open_claude.agent_def import AgentDef, get_agent_def_registry, load_agent_defs

from ..concurrency import (
    AdmissionController,
    AdmissionRejected,
    Limits,
    RequestPrincipal,
    SessionSlot,
    SessionSlotRegistry,
    TurnLease,
    clear_current_cancel,
    get_limits,
    reset_limits,
    reset_resources,
    set_current_cancel,
)
from ..llm.provider import stream_message
from ..llm.registry import list_models
from ..llm.runtime_config import (
    get_api_key_status,
    get_config as get_llm_config,
    set_api_key,
)
from ..paths import (
    CHARTS_DIR,
    DATABASES_DIR,
    GRAPHS_DIR,
    HTML_DIR,
    SPREADSHEETS_DIR,
    WORKBENCH_LOCAL_DIR,
    project_path,
    project_source_file,
)
from ..ontology.store import OntologyStore
from ..ontology.remote import OntologyApiError, RemoteOntologyClient
from ..ontology.remote_retriever import RemoteGraphRetriever
from ..x360.client import X360ProcessDefinitionClient
from ..ontology.graph import build_graph
from ..report import ReportStore, parser_availability
from ..report.store import ReportStorageUnavailable, report_prompt_block
from ..recovery import RecoveryState, WAITING_USER
from ..tools import build_source_executors, register_all
from ..tools.graph_tools import GRAPH_TOOL_NAMES
from ..tools.sql_tools import (
    DEFAULT_DORIS_DATABASE,
    DEFAULT_DORIS_API_URL,
    DEFAULT_DORIS_DRIVER,
    DEFAULT_DORIS_JDBC_URL,
    DEFAULT_DORIS_PASSWORD,
    DEFAULT_DORIS_USERNAME,
    DorisConn,
    DorisHttpConn,
)
from .conversations import (
    ArchivedConversationError, ArchiveMirrorUnavailable, ConversationStore,
    bounded_agentkit, is_internal_user_message,
    sanitize_source_config, write_conversation_snapshot,
)
from .report_pg import PostgresReportStore
from .cockpit_sessions import (
    checked_id as cockpit_session_id, cockpit_store, legacy_ids, previous_owner, verified_owner,
)
from ..runtime.session import TurnContext, AgentSession as WebSession


logger = logging.getLogger(__name__)


REPORT_AGENT_NAME = "report-analyst"
REPORTGEN_AGENT_NAME = "report-generator"
_LEGACY_COCKPIT_HANDOFFS: dict[str, dict] = {}
REPORTGEN_AGENT_NAME = "report-generator"
# 规则引擎: the rule-writing Agent of the /rule-engine page.  Its sessions are
# kept apart from the chat sessions (own registry, own turn-slot mode).
RULE_ENGINE_AGENT_NAME = "rule-engine"
RULE_ENGINE_MODE = "rule-engine"
_RULE_ENGINE_SESSIONS: "dict[str, tuple[Any, Any]]" = {}
_RULE_ENGINE_LOCK = threading.Lock()
_RULE_ENGINE_SESSION_CAP = 30

# Hard cap so the multi-report system prompt doesn't blow past the model's
# context window. 5 × ~12k chars/report ≈ 60k chars total — same budget as
# the previous single-report path. Selecting more than this returns 400.
MAX_ACTIVE_REPORTS = 5
# Total character budget across all selected reports (split evenly).
TOTAL_REPORT_CHARS = 60_000


STATIC_DIR = Path(__file__).parent / "static"


# ---------------------------------------------------------------------------
# Phase-3 coordination defaults (single-process safe, bounded)
# ---------------------------------------------------------------------------
_DEFAULT_COORDINATION_LEASE_TTL = 60.0
_DEFAULT_COORDINATION_HEARTBEAT = _DEFAULT_COORDINATION_LEASE_TTL / 3.0

# Opt-in LangGraph experiment.  The default remains the production
# WebSession; these names only isolate the optional HTTP side path.
LANGGRAPH_EXPERIMENT_ENV = "CHATBI_ENABLE_LANGGRAPH_EXPERIMENT"
EXPERIMENTAL_LANGGRAPH_MODE = "experimental-langgraph"
_TRUE_ENV_VALUES = frozenset({"1", "true", "yes", "on"})


def _env_coordination_float(
    env: dict[str, str], name: str, default: float
) -> float:
    raw = str(env.get(name, "")).strip()
    if not raw:
        return default
    try:
        return float(raw)
    except (TypeError, ValueError):
        raise ValueError(f"{name} must be a number of seconds, got {raw!r}")


class AppState:
    """Singleton holding the ontology store and the (single) active session."""

    def __init__(self) -> None:
        self.cwd: str = ""
        self.ontology_store: Optional[OntologyStore] = None
        self.remote_ontology: Optional[RemoteOntologyClient] = None
        # The manager catalog is a runtime dependency for source switching,
        # not a process-startup dependency. Keep its last error for the UI.
        self.remote_catalog_error: str = ""
        self.remote_catalog_last_attempt: float = 0.0
        self.ontology_backend: str = os.environ.get("ONTOLOGY_BACKEND", "local").strip().lower()
        self.ontology_namespace: str = os.environ.get("ONTOLOGY_NAMESPACE", "").strip()
        self.agent_def: Optional[AgentDef] = None
        self.session: Optional[WebSession] = None
        # Named browser sessions own both their conversation and their source
        # snapshot. The legacy singleton remains the empty-id compatibility
        # path for existing API clients and tests.
        self.sessions: dict[str, WebSession] = {}
        self.source_contexts: dict[str, SimpleNamespace] = {}
        # Experimental LangGraph sessions are deliberately kept in separate
        # registries.  They must never share state, slots or source snapshots
        # with the production data sessions above.
        self.experimental_sessions: dict[str, WebSession] = {}
        self.experimental_source_contexts: dict[str, SimpleNamespace] = {}
        self.db_path: str = ""
        self.ontology_path: str = ""
        # --- Doris (MySQL protocol) data source -------------------------
        # When `use_doris` is True the SQL tools query Apache Doris over the
        # MySQL wire protocol instead of the local SQLite `db_path`. The
        # connection params seed the 数据源设置 UI fields and can be overridden
        # via DORIS_* env vars. Password is empty by default ("当前没有密码").
        self.doris_jdbc_url: str = os.environ.get("DORIS_JDBC_URL", DEFAULT_DORIS_JDBC_URL)
        self.doris_driver: str = os.environ.get("DORIS_DRIVER", DEFAULT_DORIS_DRIVER)
        self.doris_username: str = os.environ.get("DORIS_USERNAME", DEFAULT_DORIS_USERNAME)
        self.doris_password: str = os.environ.get("DORIS_PASSWORD", DEFAULT_DORIS_PASSWORD)
        # Active Doris database (schema). SQL references tables db-qualified,
        # e.g. `ontology_demo_scm_po.poheader`.
        self.doris_database: str = os.environ.get("DORIS_DATABASE", DEFAULT_DORIS_DATABASE)
        self.doris_api_url: str = os.environ.get("DORIS_API_URL", DEFAULT_DORIS_API_URL)
        self.use_doris: bool = False
        # --- Ontology retrieval mode ------------------------------------
        # "semantic" (default): retrieve ontology knowledge from the local
        # workbook or the configured remote ontology API. "graph": enable the
        # bounded GraphContext/GraphExpand tools; in remote mode these call the
        # production ontology service rather than the local workbook.
        self.retrieval_mode: str = os.environ.get("RETRIEVAL_MODE", "semantic")
        self.graph_path: str = os.environ.get("GRAPH_PATH", "")
        # --- Report-analysis mode ---------------------------------------
        # Multiple reports may be active simultaneously. The ordered list
        # below preserves the user's selection order so prompt sections,
        # attach-chip labels, and the agent's report-numbering all line up.
        self.report_store: Optional[ReportStore] = None
        self.report_session: Optional[WebSession] = None
        self.report_sessions: dict[str, WebSession] = {}
        self.report_ids_by_session: dict[str, list[str]] = {}
        self.report_db_by_session: dict[str, bool] = {}
        self.active_report_ids: list[str] = []
        self.report_with_db: bool = False
        # --- Conversation history (restorable 最近 list) -----------------
        self.conversation_store: Optional[ConversationStore] = None
        # Optional canonical history endpoint. Local development can point to
        # the server so every completed turn is mirrored there.
        self.conversation_sync_url: str = os.environ.get("CONVERSATION_SYNC_URL", "").strip().rstrip("/")
        # --- 角色选择(用户画像 + Agent 回答风格偏好)-------------------
        # Injected into every session's system prompt so the agent adapts its
        # depth / terminology / tone. Empty = no role preference applied.
        self.user_role: str = ""
        self.agent_pref: str = ""
        self.roles_by_session: dict[str, tuple[str, str]] = {}

        # --- Phase-1 concurrency governance -----------------------------
        # registry_lock guards the session/source/report registries; slot
        # locks live inside SessionSlotRegistry (see bi_agent/concurrency.py
        # for the documented lock order: registry -> slot -> session state ->
        # conversation store; never hold the registry lock across network
        # calls, never wait on a global semaphore while holding a session
        # state lock).
        self.registry_lock = threading.RLock()
        self.session_slots = SessionSlotRegistry()
        self.admission = AdmissionController(get_limits())
        self.turn_counter = 0
        # --- Phase-3 shared coordination --------------------------------
        # Safe local default: no shared backend until the application
        # configure() path installs one (local in-memory or Redis) through
        # configure_coordination_from_env().
        self.coordination_backend: Optional[Any] = None
        self.coordination_instance_id: str = ""
        self.coordination_lease_ttl_seconds: float = _DEFAULT_COORDINATION_LEASE_TTL
        self.coordination_heartbeat_seconds: float = _DEFAULT_COORDINATION_HEARTBEAT
        self.coordination_health: dict[str, str] = {
            "status": "local",
            "effective_mode": "local",
        }

    # --- Phase-3 shared coordination -----------------------------------
    def _coordination_has_active_turns(self) -> bool:
        """True when any slot is busy or admission has active grants.  A live
        backend must never be hot-swapped while old tickets/leases exist."""
        with self.registry_lock:
            for slot in list(getattr(self.session_slots, "_slots", {}).values()):
                if getattr(slot, "busy", False):
                    return True
        snap = self.admission.snapshot()
        return int(snap.get("active") or 0) > 0

    def configure_coordination(
        self,
        *,
        backend: Any,
        instance_id: str,
        lease_ttl_seconds: float,
        heartbeat_seconds: float,
    ) -> None:
        """Install ONE shared backend into the real turn guards.

        Both ``session_slots`` and ``admission`` receive the same backend so
        cross-instance session leases and global/principal admission share the
        same state.  Rejected when a live turn would make a hot swap unsafe.
        """
        instance_id = str(instance_id or "").strip()
        ttl = float(lease_ttl_seconds)
        heartbeat = float(heartbeat_seconds)
        if not instance_id:
            raise ValueError("coordination instance_id must be non-empty")
        if len(instance_id) > 128:
            raise ValueError("coordination instance_id must be bounded (<= 128 chars)")
        if ttl <= 0:
            raise ValueError("coordination lease TTL must be > 0")
        if heartbeat <= 0:
            raise ValueError("coordination heartbeat must be > 0")
        if heartbeat >= ttl / 2.0:
            raise ValueError("coordination heartbeat must be < TTL / 2")
        if self._coordination_has_active_turns():
            raise RuntimeError(
                "cannot hot-swap coordination backend while turns are active"
            )
        limits = get_limits()
        self.coordination_backend = backend
        self.coordination_instance_id = instance_id
        self.coordination_lease_ttl_seconds = float(ttl)
        self.coordination_heartbeat_seconds = float(heartbeat)
        self.session_slots = SessionSlotRegistry(
            shared_backend=backend, instance_id=instance_id
        )
        self.admission = AdmissionController(
            limits, shared_backend=backend, instance_id=instance_id
        )
        self.coordination_health = self._bounded_coordination_health(backend)

    def configure_coordination_from_env(
        self,
        env: Optional[dict[str, str]] = None,
        redis_factory: Optional[Any] = None,
    ) -> None:
        """Build the coordination backend from configuration and install it.

        Resolves through ``bi_agent.concurrency.build_coordination_backend``
        at call time (never a cached local reference) so the entry stays
        patchable and the factory is invoked exactly once per configure.
        """
        env = os.environ if env is None else env
        # Import inside the method: the shared module is re-exported by
        # bi_agent.concurrency and must stay resolvable under patches.
        from bi_agent import concurrency as _concurrency

        backend = _concurrency.build_coordination_backend(
            env, redis_factory=redis_factory
        )
        instance_id = str(env.get("CHATBI_INSTANCE_ID", "")).strip()
        if not instance_id:
            instance_id = self._default_coordination_instance_id()
        ttl = _env_coordination_float(
            env, "CHATBI_LEASE_TTL_SECONDS", _DEFAULT_COORDINATION_LEASE_TTL
        )
        heartbeat = _env_coordination_float(
            env, "CHATBI_LEASE_HEARTBEAT_SECONDS", ttl / 3.0
        )
        self.configure_coordination(
            backend=backend,
            instance_id=instance_id,
            lease_ttl_seconds=ttl,
            heartbeat_seconds=heartbeat,
        )

    @staticmethod
    def _default_coordination_instance_id() -> str:
        """Bounded, non-empty per-process id used when CHATBI_INSTANCE_ID is
        not configured (never includes credentials)."""
        return f"{socket.gethostname()}-{os.getpid()}"[:128]

    @staticmethod
    def _bounded_coordination_health(backend: Any) -> dict[str, str]:
        try:
            raw = backend.health() or {}
        except Exception:
            raw = {}
        return {
            "status": str(raw.get("status") or "local"),
            "effective_mode": str(raw.get("effective_mode") or "local"),
        }

    def start_turn_heartbeat(
        self,
        slot: Any,
        lease: Optional[TurnLease],
        cancel_event: Optional[threading.Event],
    ) -> Any:
        """Start an owner-validated lease heartbeat for a SHARED turn.

        Plain local leases (``fence == 0``, no backend) get a no-op guard so
        single-process mode never spawns heartbeat threads.  Shared leases
        renew with the configured TTL; a lost/expired/mismatched lease sets
        the turn's cancel event and the thread exits.
        """
        if lease is None or int(getattr(lease, "fence", 0) or 0) <= 0:
            return _NoopTurnHeartbeat()
        return _TurnHeartbeat(self, slot, lease, cancel_event)


class _NoopTurnHeartbeat:
    """Guard returned for plain local leases: nothing to keep alive."""

    __slots__ = ()

    def stop(self) -> None:
        return None

    def join(self, timeout: Optional[float] = None) -> None:
        return None

    def is_alive(self) -> bool:
        return False


class _TurnHeartbeat:
    """Daemon heartbeat renewing one shared turn lease until stop/cancel.

    Uses ``Event.wait(interval)`` (never an uninterruptible long sleep), is a
    daemon thread (cannot block process exit) and only touches lease state —
    never session content or business results.
    """

    def __init__(
        self,
        state: AppState,
        slot: Any,
        lease: TurnLease,
        cancel_event: Optional[threading.Event],
    ) -> None:
        self._state = state
        self._slot = slot
        self._lease = lease
        self._cancel = cancel_event
        self._stop_event = threading.Event()
        self._thread = threading.Thread(
            target=self._run,
            name="chatbi-turn-heartbeat",
            daemon=True,
        )
        self._thread.start()

    def _run(self) -> None:
        interval = max(
            0.001, float(self._state.coordination_heartbeat_seconds or 1.0)
        )
        while not self._stop_event.is_set():
            if self._cancel is not None and self._cancel.is_set():
                break
            try:
                ok = self._slot.heartbeat(
                    self._lease,
                    self._cancel,
                    lease_ttl_seconds=self._state.coordination_lease_ttl_seconds,
                )
            except Exception:
                # Redis errors must not kill the app; a failed renew means the
                # lease can no longer be trusted -> cancel the turn.
                ok = False
            if not ok:
                if self._cancel is not None:
                    self._cancel.set()
                break
            self._stop_event.wait(interval)

    def stop(self) -> None:
        self._stop_event.set()

    def join(self, timeout: Optional[float] = None) -> None:
        self._thread.join(timeout=timeout)

    def is_alive(self) -> bool:
        return self._thread.is_alive()


STATE = AppState()


# Tool list for "启用数据库查询" mode — mirrors the report-analyst agent def.
# ChartGenerateMultiDim is included because deep-insight drill-down requires
# running multi-dim SQL queries; only meaningful when DB tools are on.
REPORT_DB_TOOLS: list[str] = [
    "Ontology-SemanticQuery", "Ontology-TermDisambiguate", "MetricCalculation", "Ontology-RelationQuery",
    "Ontology-EntityDescribe", "ListBusinessObjects", "Ontology-MetricQuery", "Ontology-FactQuery", "ListTables",
    "DescribeTable", "ChartGenerate", "ChartGenerateMultiDim",
    "TableGenerate", "AskUser",
]
# Pure-mode: visualization (chart + structured table over report data) and
# AskUser for disambiguation — no ontology/SQL. Table generation is part
# of the visualization-skill bundle the report-analyst SOP requires.
# ChartGenerateMultiDim NOT included: deep-insight drill-down depends on
# running per-dim SQL, which pure mode doesn't have access to.
REPORT_PURE_TOOLS: list[str] = ["ChartGenerate", "TableGenerate", "AskUser"]


# ---------------------------------------------------------------------------
# 角色选择(用户画像 + Agent 回答风格)
# ---------------------------------------------------------------------------
# Each entry: key -> (label, prompt description). The selected pair is rendered
# into a system-prompt block so the agent adapts depth, terminology and tone.
USER_ROLES: dict[str, tuple[str, str]] = {
    "finance": (
        "财务分析师",
        "用户是财务分析师,熟悉会计科目、报表勾稽与口径;回答可使用专业财务术语,"
        "重点放在数字准确性、口径一致与异常勾稽。",
    ),
    "business": (
        "业务负责人",
        "用户是业务负责人,关注经营结果与业务动因;回答应少用纯财务术语,多用业务语言"
        "解释数字背后的经营含义,并给出可执行建议。",
    ),
    "exec": (
        "管理层",
        "用户是管理层(高管),时间有限;回答先给结论与关键风险/机会,再给少量支撑数据,"
        "避免冗长的过程细节。",
    ),
    "data": (
        "数据工程师",
        "用户是数据工程师,关注取数过程;回答可展示 SQL、涉及的表/字段、口径与数据来源,"
        "便于复核与复用。",
    ),
}
AGENT_PREFS: dict[str, tuple[str, str]] = {
    "audit": (
        "严谨审计型",
        "以严谨审计的口吻作答:强调口径定义、数据来源与可验证性,对不确定处主动标注"
        "假设与风险,不臆测。",
    ),
    "advisor": (
        "业务顾问型",
        "以业务顾问的口吻作答:在给出数据的同时提供洞察、归因与下一步建议。",
    ),
    "tutor": (
        "教学讲解型",
        "以教学讲解的口吻作答:解释关键概念与计算过程,循序渐进,必要时举例。",
    ),
    "concise": (
        "简洁高效型",
        "以简洁高效的口吻作答:直接给结论与关键数字,尽量精炼,避免冗长铺垫。",
    ),
}


def _role_values(session_id: Optional[str] = None) -> tuple[str, str]:
    key = _session_key(session_id)
    if key and key in STATE.roles_by_session:
        return STATE.roles_by_session[key]
    return STATE.user_role, STATE.agent_pref


def _role_block(session_id: Optional[str] = None) -> Optional[str]:
    """Render the 用户画像/回答风格 system-prompt block from STATE, or None."""
    user_role, agent_pref = _role_values(session_id)
    user = USER_ROLES.get(user_role)
    pref = AGENT_PREFS.get(agent_pref)
    if not user and not pref:
        return None
    lines = ["# 用户画像与回答偏好", ""]
    if user:
        lines.append(f"- 自身角色:{user[0]} —— {user[1]}")
    if pref:
        lines.append(f"- 回答风格:{pref[0]} —— {pref[1]}")
    lines.append("")
    lines.append("请在保证数据准确的前提下,按上述用户角色与回答风格组织你的回答。")
    return "\n".join(lines)


def _doris_http_conn(
    api_url: str,
    database: str,
    remote: Optional[RemoteOntologyClient] = None,
) -> DorisHttpConn:
    """Build a Doris connection carrying only this source's ontology identity."""
    return DorisHttpConn(
        api_url,
        database,
        repository_id=(remote.repository_id if remote else ""),
        app_id=(remote.app_id if remote else ""),
        auth_token=(remote.auth_token if remote else ""),
    )


# ---------------------------------------------------------------------------
# Bootstrap
# ---------------------------------------------------------------------------

def configure(
    cwd: str,
    ontology_path: str,
    db_path: str,
    agent_name: str = "bi-analyst",
    use_doris: bool = False,
    process360_only: bool = False,
) -> None:
    """Load ontology, register tools, select agent def. Call once before serving."""
    # API keys are checked per-provider at call time:
    #   - Claude models need ANTHROPIC_API_KEY
    #   - Qwen models need DASHSCOPE_API_KEY (or QWEN_API_KEY)
    #   - Team gateway models need TEAM_API_KEY
    # The server boots regardless; failures surface when the user hits that model.

    STATE.cwd = cwd
    STATE.db_path = db_path
    STATE.ontology_path = ontology_path
    STATE.use_doris = use_doris
    remote_mode = STATE.ontology_backend in {"production", "remote"}
    if process360_only:
        # Customer cockpit/MCP boot has no remote ontology or Doris dependency.
        STATE.ontology_backend = "local"
        STATE.ontology_store = OntologyStore()
        STATE.remote_ontology = None
        STATE.use_doris = False
    elif remote_mode:
        # Environment isolation is kept: the gateway host comes from this
        # deployment's own public URL (MCP_PUBLIC_BASE_URL / APP_PUBLIC_URL),
        # never from a repository default. Explicit env values still win.
        discovered_base = _discover_ontology_base_url()
        if not discovered_base:
            raise RuntimeError(
                "远程本体模式无法确定网关地址：请设置 ONTOLOGY_BASE_URL，"
                "或提供本部署的 MCP_PUBLIC_BASE_URL / APP_PUBLIC_URL，"
                "以便按 <host>/api/gateway2/ontology 自动发现。"
            )
        discovered_doris = _discover_doris_api_url(discovered_base)
        if not discovered_doris:
            raise RuntimeError("远程本体模式缺少 DORIS_API_URL，且无法从本体网关推导。")
        os.environ.setdefault("ONTOLOGY_BASE_URL", discovered_base)
        os.environ.setdefault("DORIS_API_URL", discovered_doris)
        # Production is remote-only: do not open, validate, or retain an Excel
        # workbook. The empty store only satisfies legacy render/session types;
        # every ontology executor and browse endpoint is remote-bound below.
        STATE.ontology_store = OntologyStore()
        try:
            STATE.remote_ontology = RemoteOntologyClient.from_env()
        except ValueError as e:
            raise RuntimeError(f"远程本体配置无效: {e}") from e
        try:
            with mal_account.account_scope(
                    mal_account.account() or mal_account.background_account()):
                catalog = _remote_repository_catalog(STATE.remote_ontology)
        except OntologyApiError as e:
            # The manager catalog is needed for source switching, not for
            # booting the workbench. Keep the configured repository and the
            # existing paired Doris defaults; ontology calls will report the
            # dependency error if the remote service is still down.
            STATE.remote_catalog_error = str(e)
            STATE.remote_catalog_last_attempt = time.monotonic()
            STATE.ontology_namespace = STATE.ontology_namespace or STATE.remote_ontology.namespace
            STATE.remote_ontology.namespace = STATE.ontology_namespace
            print(
                "[bi-agent-web] warning: remote ontology catalog unavailable; "
                f"source selection/query will report the dependency error: {e}"
            )
        else:
            STATE.remote_catalog_error = ""
            STATE.remote_catalog_last_attempt = 0.0
            repository, fallback = _resolve_remote_repository(
                catalog, STATE.remote_ontology.repository_id,
            )
            if repository is None:
                # ONTOLOGY_REPOSITORY_ID is optional: pick a usable repository
                # from the platform catalog instead of failing on a stale id.
                repository = STATE.remote_ontology.discover_repository(catalog)
                if repository is None:
                    available_ids = ", ".join(str(item["id"]) for item in catalog) or "（目录为空）"
                    raise RuntimeError(
                        "远程本体目录中没有可用的本体库（需要 namespace 与 dorisDatabase）"
                        f"（该环境目录里的编号：{available_ids}）。"
                    )
                print(
                    "[bi-agent-web] warning: ONTOLOGY_REPOSITORY_ID "
                    f"{STATE.remote_ontology.repository_id or '未设置'} is unavailable; "
                    f"auto-selected repository {repository['id']} "
                    f"({repository['name']} / {repository.get('namespace')} / "
                    f"{repository.get('dorisDatabase')}).",
                    flush=True,
                )
            if not repository["dorisDatabase"]:
                raise RuntimeError(f"远程本体库 {repository['name']} 未配置 dorisDatabase")
            if not repository["namespace"]:
                raise RuntimeError(f"远程本体库 {repository['name']} 未配置 namespaceCode")
            if fallback is not None:
                print(
                    "[bi-agent-web] warning: configured ontology repository "
                    f"{STATE.remote_ontology.repository_id} is unavailable; using verified "
                    f"compatibility repository {repository['id']} "
                    f"({repository['name']} / {repository['namespace']} / "
                    f"{repository['dorisDatabase']}). "
                    "Update ONTOLOGY_REPOSITORY_ID when deployment configuration is available.",
                    flush=True,
                )
            STATE.remote_ontology.repository_id = repository["id"]
            STATE.ontology_namespace = repository["namespace"]
            STATE.doris_database = repository["dorisDatabase"]
            STATE.remote_ontology.namespace = repository["namespace"]
        STATE.use_doris = True
    else:
        STATE.ontology_store = OntologyStore.from_xlsx(ontology_path)
        STATE.remote_ontology = None

    doris_conn = (
        _doris_http_conn(STATE.doris_api_url, STATE.doris_database, STATE.remote_ontology)
        if STATE.use_doris else None
    )
    register_all(
        STATE.ontology_store,
        db_path,
        doris=doris_conn,
        remote_ontology=STATE.remote_ontology,
    )
    STATE.sessions.clear()
    STATE.source_contexts.clear()
    STATE.experimental_sessions.clear()
    STATE.experimental_source_contexts.clear()
    STATE.report_sessions.clear()
    STATE.report_ids_by_session.clear()
    STATE.report_db_by_session.clear()
    STATE.roles_by_session.clear()
    # Concurrency registries are process state: rebuild them so a re-configure
    # (or test setUp) starts from a clean slate.
    STATE.session_slots = SessionSlotRegistry()
    STATE.admission = AdmissionController(get_limits())
    STATE.turn_counter = 0
    # Production wiring for phase-3 shared coordination: the same backend is
    # installed into session_slots + admission (local in-memory by default,
    # Redis when CHATBI_COORDINATION_MODE=redis).  A redis closed-policy
    # failure raises here so the application never starts without a valid
    # coordination mode.
    STATE.configure_coordination_from_env(os.environ)

    load_agent_defs(cwd)
    reg = get_agent_def_registry()
    agent_def = reg.get(agent_name)
    if not agent_def:
        available = ", ".join(reg.list_names()) or "(none)"
        raise RuntimeError(f"Agent '{agent_name}' not found. Available: {available}")
    STATE.agent_def = agent_def
    from open_claude.tools import register_tool as _register_tool
    _LEGACY_COCKPIT_HANDOFFS.clear()
    # 规则引擎: saved scripts live under <cwd>/dataset/rule_engine (or
    # RULE_ENGINE_DIR); the Agent's tools bind per rule-engine session.
    from ..rule_engine import agent as _rule_engine_agent
    from ..rule_engine import store as _rule_engine_store
    _rule_engine_store.configure(cwd)
    for _schema in _rule_engine_agent.schemas():
        _register_tool(_schema, _rule_engine_agent.unbound_executor)
    with _RULE_ENGINE_LOCK:
        _RULE_ENGINE_SESSIONS.clear()

    # Conversation history: files are the fast path; when the PG mirror is
    # configured, restore any PG-only records into the dataset before opening
    # the store, so a fresh container/deployment keeps the history.
    durable_reports = None
    try:
        from . import conversation_pg
        pg_config = conversation_pg.config()
        if pg_config is not None:
            durable_reports = PostgresReportStore(pg_config)
            conversation_pg.ensure_table(pg_config)
            restored = conversation_pg.restore(cwd)
            if any(restored.values()):
                print(f"[bi-agent-web] conversation PG restore: {restored}")
    except Exception as exc:  # the mirror must never block startup
        print(f"[bi-agent-web] warning: conversation PG mirror unavailable: {exc}")

    STATE.report_store = ReportStore(cwd, durable=durable_reports)
    # Conversation store (restorable history for the sidebar 「最近」list)
    STATE.conversation_store = ConversationStore(cwd)
    migrated_titles = STATE.conversation_store.last_title_migrations
    if migrated_titles:
        print(f"[bi-agent-web] canonicalized {migrated_titles} conversation title(s)")
    print(
        f"[bi-agent-web] history_root={STATE.conversation_store.root} "
        f"scanned={STATE.conversation_store.last_title_migration_scanned} "
        f"corrected={migrated_titles} "
        f"unresolved={STATE.conversation_store.last_unresolved_title_migrations} "
        f"index_entries={STATE.conversation_store.last_index_rebuild_count} "
        "authority=local sync=disabled"
    )

    # Generated charts are served by the /charts route below so old files that
    # reference the public ECharts CDN can be rewritten to our local asset.
    project_path(cwd, CHARTS_DIR).mkdir(parents=True, exist_ok=True)


# ---------------------------------------------------------------------------
# 应用元信息（部署清单）
# ---------------------------------------------------------------------------
APP_NAME = "eimosp-ontology-agentic-analytics"              # 应用名（容器/服务/配置中心统一使用）
APP_DISPLAY_NAME = "eimosp-ontology-agentic-analytics 智能分析"  # 产品名
APP_VERSION = "ontology-v0.3.6"                 # 与 pyproject.toml / docs/versions 保持同步
def _default_app_port() -> int:
    """实际监听端口来源：优先 APP_PORT 环境变量（容器内 Dockerfile 显式注入 8080），
    缺省回退非容器本地默认端口 8765。"""
    raw = os.environ.get("APP_PORT")
    if not raw:
        return 8765
    try:
        return int(raw)
    except ValueError:
        return 8765


APP_PORT = _default_app_port()         # 实际监听端口；启动时由 set_runtime_port 同步
APP_STARTED_AT = time.monotonic()      # 进程启动时刻（健康检查 uptime 使用）


def set_runtime_port(port: int) -> None:
    """让 /healthz 响应中的 port 字段反映进程实际监听端口，而不是硬编码固定值。"""
    global APP_PORT
    APP_PORT = int(port)


# ---------------------------------------------------------------------------
# 可配置外部 base path（网关子路径部署）
# ---------------------------------------------------------------------------
def _normalize_app_root_path(raw: str) -> str:
    """Normalize APP_ROOT_PATH, or fail fast on invalid values.

    Accepted forms and results:
        ""          -> ""
        "/"         -> ""
        "api/foo/"  -> "/api/foo"
        "/api/foo/" -> "/api/foo"

    Any protocol/domain/query/fragment/duplicated-slash/`.`/`..` input raises
    ValueError mentioning APP_ROOT_PATH so a misconfigured gateway prefix can
    never silently fall back to root-path serving.
    """
    value = str(raw or "").strip()
    if not value or value == "/":
        return ""
    if value.startswith("/"):
        value = value[1:]
    if ":" in value or "://" in value:
        raise ValueError(
            "APP_ROOT_PATH 不能包含协议、域名或冒号: %r" % (raw,)
        )
    if "?" in value or "#" in value:
        raise ValueError(
            "APP_ROOT_PATH 不能包含查询串或 fragment: %r" % (raw,)
        )
    if "\\" in value:
        raise ValueError("APP_ROOT_PATH 不能包含反斜杠: %r" % (raw,))
    value = value.rstrip("/")
    if not value:
        raise ValueError(
            "APP_ROOT_PATH 只接受空值或合法路径前缀，不能只含斜杠: %r" % (raw,)
        )
    segments = value.split("/")
    for segment in segments:
        if segment in ("", ".", ".."):
            raise ValueError(
                "APP_ROOT_PATH 含空段、'.' 或 '..'，拒绝: %r" % (raw,)
            )
    return "/" + value


APP_ROOT_PATH = _normalize_app_root_path(os.environ.get("APP_ROOT_PATH", ""))


class _AppRootPathStripMiddleware:
    """Strip an already-present external base path before FastAPI routing.

    A production gateway normally removes APP_ROOT_PATH and forwards internal
    paths using ASGI root_path semantics.  This guard also tolerates clients or
    load balancers that pass the full external URL, so /workbench, /api/*,
    /charts/* and /healthz still route without registering a second set of
    prefixed routes.

    Starlette matches routes with ``get_route_path``, which strips
    ``scope["root_path"]`` from ``scope["path"]``.  FastAPI already sets
    ``root_path`` to APP_ROOT_PATH, so the prefix must be removed from both
    keys (or from neither); leaving them out of sync makes mounted
    ``/static`` files resolve with a duplicated ``static/`` segment and 404.
    """

    def __init__(self, app: Any, prefix: str) -> None:
        # Starlette builds middleware as ``cls(app=..., **options)``.
        self.inner = app
        self.prefix = prefix

    async def __call__(self, scope: dict, receive: Any, send: Any) -> None:
        if scope.get("type") == "http" and self.prefix:
            path = scope.get("path") or ""
            root_path = scope.get("root_path") or ""
            if path == self.prefix or path.startswith(self.prefix + "/"):
                scope["path"] = path[len(self.prefix):] or "/"
                if root_path == self.prefix or root_path.startswith(self.prefix + "/"):
                    scope["root_path"] = root_path[len(self.prefix):]
            elif root_path and not (
                path == root_path or path.startswith(root_path + "/")
            ):
                # Proxy stripped the prefix before forwarding but still reports
                # it; mounted apps require path to contain root_path.
                scope["root_path"] = ""
        await self.inner(scope, receive, send)


# ---------------------------------------------------------------------------
# FastAPI app
# ---------------------------------------------------------------------------

app = FastAPI(title=APP_DISPLAY_NAME, version=APP_VERSION, root_path=APP_ROOT_PATH)
# Compress JSON and the large versioned frontend assets when the browser
# advertises gzip support. The threshold avoids spending CPU on tiny assets;
# Brotli can still be supplied by a reverse proxy without changing endpoints.
app.add_middleware(mal_account.AccountMiddleware, remote_enabled=lambda: STATE.remote_ontology is not None)
app.add_middleware(GZipMiddleware, minimum_size=1024, compresslevel=6)
# The prefix guard must sit outside the router so the external path is stripped
# before any route matching happens.
app.add_middleware(_AppRootPathStripMiddleware, prefix=APP_ROOT_PATH)


@app.get("/charts/{filename:path}")
def serve_chart(filename: str):
    """Serve standalone charts with a local ECharts fallback.

    Historical chart HTML files were generated with a CDN script URL. Replacing
    that URL at response time keeps old history links renderable in offline or
    restricted browser environments too.
    """
    charts_dir = project_path(STATE.cwd, CHARTS_DIR)
    target = (charts_dir / filename).resolve()
    if charts_dir not in target.parents or not target.is_file():
        raise HTTPException(404, "图表不存在")
    if target.suffix.lower() == ".html":
        html = target.read_text(encoding="utf-8", errors="replace")
        html = html.replace(
            "https://cdn.jsdelivr.net/npm/echarts@5/dist/echarts.min.js",
            f"{APP_ROOT_PATH}/static/vendor/echarts.min.js",
        )
        return HTMLResponse(html)
    return FileResponse(target)


class ChatRequest(BaseModel):
    message: str
    visible_user_text: Optional[str] = None
    session_id: Optional[str] = None
    # V6.1 handoff scope: source/anchor/period/filters/evidence.  It is folded
    # into the model-visible prompt while `visible_user_text` stays the plain
    # question the user typed (spec §3.2, §4.1).
    scope: Optional[dict[str, Any]] = None
    # Set by the analysis page on the first turn after a card's 深度分析 click.
    analysis360_handoff: Optional[str] = None
    # Set by the cockpit 智能助手 panel: a 360 session that starts from the
    # user's own question instead of a card clause.
    analysis360_direct: bool = False


class Analysis360HandoffRequest(BaseModel):
    kind: str
    clause: dict
    period: Optional[str] = None
    measurementDate: Optional[str] = None
    card: Optional[dict] = None
    siblings: Optional[List[dict]] = None
    facts: Optional[List[dict]] = None


class ChoiceRequest(BaseModel):
    # Multi-select (preferred). Single-pick clients can send lists of length 1.
    choice_ids: Optional[List[str]] = None
    choice_labels: Optional[List[str]] = None
    # Back-compat: legacy single-pick fields.
    choice_id: Optional[str] = None
    choice_label: Optional[str] = None
    session_id: Optional[str] = None

    def normalized(self) -> tuple[List[str], List[str]]:
        ids = list(self.choice_ids or [])
        labels = list(self.choice_labels or [])
        if not ids and self.choice_id is not None:
            ids = [self.choice_id]
        if not labels and self.choice_label is not None:
            labels = [self.choice_label]
        if not ids or not labels or len(ids) != len(labels):
            raise HTTPException(
                400, "choice_ids/choice_labels must be non-empty lists of equal length",
            )
        return ids, labels


class ConfigUpdate(BaseModel):
    model_config = ConfigDict(protected_namespaces=())
    model_key: Optional[str] = None
    max_tokens: Optional[int] = None
    temperature: Optional[float] = None
    thinking: Optional[bool] = None
    # API keys — pass a plain string to set, "" to clear, None/omit = no change
    anthropic_api_key: Optional[str] = None
    qwen_api_key: Optional[str] = None
    deepseek_api_key: Optional[str] = None
    team_api_key: Optional[str] = None


# Sentinel `database` value meaning "use the Doris (MySQL protocol) source"
# instead of a local .db file. Surfaced as a selectable option in /api/sources.
DORIS_SOURCE_VALUE = "__doris_api__"
REMOTE_ONTOLOGY_PREFIX = "__metaerp_repository__:"
REMOTE_DORIS_PREFIX = "__doris_repository__:"

# Temporary compatibility for the pdt-dev deployment that still injects the
# retired repository ID 3. The fallback is deliberately narrow: it is only
# accepted when the catalog contains the exact repository, namespace and Doris
# database verified for the 亿纬锂能 (ywln) source. Any catalog drift keeps the
# original fail-fast behavior instead of silently querying another domain.
REMOTE_REPOSITORY_COMPAT_FALLBACKS: dict[str, dict[str, str]] = {
    "3": {
        "id": "14",
        "namespace": "ywln",
        "doris_database": "ontology_ywln",
    },
}


def _public_base_url() -> str:
    """The deployment's public base URL, used only to discover its gateway.

    Environment isolation is preserved: the host comes from this deployment's
    own public URL, never from a repository default.
    """
    for name in ("MCP_PUBLIC_BASE_URL", "CONVERSATION_SYNC_URL", "APP_PUBLIC_URL"):
        raw = os.environ.get(name, "").strip()
        if not raw:
            continue
        try:
            parsed = urlsplit(raw if "://" in raw else "http://" + raw)
        except ValueError:
            continue
        if parsed.netloc:
            return f"{parsed.scheme or 'http'}://{parsed.netloc}"
    return ""


def _discover_ontology_base_url() -> str:
    explicit = os.environ.get("ONTOLOGY_BASE_URL", "").strip()
    if explicit:
        return explicit.rstrip("/")
    host = _public_base_url()
    if not host:
        return ""
    return f"{host}/api/gateway2/ontology"


def _discover_doris_api_url(base_url: str) -> str:
    explicit = os.environ.get("DORIS_API_URL", "").strip()
    if explicit:
        return explicit
    base = base_url.rstrip("/")
    return f"{base}/agent/doris/query" if base else ""


def _resolve_remote_repository(
    catalog: list[dict[str, Any]], configured_id: str,
) -> tuple[Optional[dict[str, Any]], Optional[dict[str, str]]]:
    """Return the exact configured repository or a verified legacy fallback."""
    configured_id = str(configured_id).strip()
    repository = next((item for item in catalog if item["id"] == configured_id), None)
    if repository is not None:
        return repository, None
    expected = REMOTE_REPOSITORY_COMPAT_FALLBACKS.get(configured_id)
    if not expected:
        return None, None
    repository = next((item for item in catalog if item["id"] == expected["id"]), None)
    if repository is None:
        return None, None
    if repository.get("namespace") != expected["namespace"]:
        return None, None
    if repository.get("dorisDatabase") != expected["doris_database"]:
        return None, None
    return repository, expected


# Pseudo-source shown in 本体适配. It represents the production ontology
# service, not a local workbook.
METAERP_ONTOLOGY_VALUE = "__metaerp_ontology__"
LEGACY_PRODUCTION_ONTOLOGY_VALUE = "__production_ontology__"

#: Placeholder returned by ``GET /api/sources`` where the source previously
#: echoed a physical, secret-adjacent value (Doris JDBC connection string, HTTP
#: API URL, account name).  The real values stay server-side; the settings page
#: only needs to know whether they are configured, which the sibling
#: ``*_configured`` booleans express.  A round-trip through ``PUT /api/sources``
#: treats this placeholder as "keep the existing value" so saving an untouched
#: form never clears a configured source
#: (docs/specs/anonymous-read-surface-hardening.md §2.1/§2.3).
SOURCES_REDACTED_PLACEHOLDER = "（已配置，见服务端环境变量）"


def _redacted_source_field(value: Optional[str]) -> str:
    """Return the stable placeholder for a configured value, else ``""``."""
    return SOURCES_REDACTED_PLACEHOLDER if str(value or "").strip() else ""


def _unredact_source_field(value: Optional[str]) -> Optional[str]:
    """Map the GET placeholder back to "not provided" on the PUT side."""
    if value is not None and str(value).strip() == SOURCES_REDACTED_PLACEHOLDER:
        return None
    return value


# Retrieval modes for ontology knowledge. "semantic" = Excel-only keyword/
# semantic lookup (the original behavior); "graph" = graph-library retrieval
# (anchor on the graph, drill the sub-tree, diffuse for根因) which additionally
# needs a 图库 file. The graph-mode tools/SOP are applied in _ensure_session.
RETRIEVAL_MODES = ("semantic", "graph")
# Candidate graph-library file extensions scanned for the 图库源 dropdown.
GRAPH_PATTERNS = ("*.graphml", "*.gml", "*.kuzu", "*.graph", "*.ttl", "*.rdf")

# Graph-mode SOP addendum — appended to the bi-analyst system prompt when
# 检索模式 = 图库检索. It overrides steps 2/3 and augments step 5 (深度分析)
# with the图库扩散探索 skill; all other steps + delivery templates stay.
GRAPH_MODE_SOP = """# 图库检索模式 · SOP 调整(覆盖上文对应步骤)

当前检索模式 = **图库检索**。以下调整覆盖六步 SOP 的第 2、3 步与第 5 步(深度分析)的取数上下文方式;**其余步骤与各 Level 交付模板完全不变**。

## 第 1 步 · 意图识别(不变)
仍以识别 L1–L5 五种类型为目标,并对问题做分词,抽出其中的业务名词。

## 第 2 步 · 语义消歧(术语嫁接)
- 对问句中的业务名词,用 `Ontology-TermDisambiguate` 在术语库(术语名称 + 别名)中检索。
- 若命中术语,把该术语定义以**括号形式嫁接**回用户问题,形成"完整问题"作为后续输入。例:"采购金额是多少" → 命中术语 → 以"采购金额(企业对外采购产品和服务的金额)是多少"推进。
- **若一个名词命中多个口径不同的术语、且无法从问句上下文唯一确定**(如"客户活跃度"对应月活/周活/订单活跃),**必须调用 `AskUser` 让用户选择后再嫁接**,不要默默挑一个。
- 未命中则保持原问句。

## 第 3 步 · 上下文准备(图库锚定 + 下钻)
- 把**原始问题**分别与业务对象库、指标库匹配,确定锚点,然后调用 `Ontology-GraphContext`:
  - 先用 `query` 传业务名词,由系统在业务对象/指标库匹配锚点;**若返回多个候选锚点(业务对象或指标)且无法从问句唯一确定是哪一个,必须调用 `AskUser` 让用户确认**,再用其选定项的 `anchor` 编码调用 `Ontology-GraphContext`;仅当候选唯一或问句已明示时才直接选定,不要替用户臆断。
  - **业务对象锚点** → 返回该业务对象 + 其下逻辑实体 / 业务属性 + 其下指标的行信息。
  - **指标锚点** → 返回该指标 + 可下钻维度 + 指标维度矩阵,并自动上挂其业务对象作为新锚点、下钻该业务对象全部行信息。
- **指标下钻维度的确认**:若锚点指标的可下钻维度多于 1 个、问句又没点明下钻方向,且问题属于 L2 及以上分析,**必须调用 `AskUser` 让用户选择主下钻维度**(可多选);问句已点明("按事业部""按季度")或只有单一维度则直接采用。
- `Ontology-GraphContext` 的返回即已剪枝去重的背景上下文,直接作为后续规划与 SQL 的依据;无需再逐个 `Ontology-EntityDescribe` / `MetricCalculation`(仅在需要核对单个元素细节时才补用)。

## 第 4 步起 · 不变
规划 / SQL 执行 / 校验 / 交付,沿用上文六步 SOP 与各 Level 模板。

## 第 5 步 · 深度分析增强(仅 L3–L5,且上下文不足时)
若判定为 L3–L5(含根因分析),而 `Ontology-GraphContext` 给到的上下文不足以支撑根因/决策,可自行使用「图库扩散探索」skill `Ontology-GraphExpand`:
- 传入当前业务对象锚点(BOxxxx;传指标编码会自动定位其业务对象)。
- 它会综合活动/流程、实体关系、指标/维度/属性映射及图库中的其他有证据路径找到关联业务对象,展示关系方向与最短路径,再把这些对象作为新锚点下钻关联子树。
- **仅在已有上下文确实不够时调用**;够用就不必扩散。
"""


class OntologySubgraphRequest(BaseModel):
    session_id: str = ""
    code: str
    type: str = ""
    repository_id: str = ""
    strategy: str = "context"


_REMOTE_GRAPH_TYPES = {
    "business_object": "BusinessObject", "businessobject": "BusinessObject",
    "logical_entity": "LogicalEntity", "logicalentity": "LogicalEntity",
    "attribute": "BusinessAttribute", "business_attribute": "BusinessAttribute",
    "businessattribute": "BusinessAttribute", "metric": "Indicator",
    "indicator": "Indicator", "dimension": "Dimension", "activity": "Activity",
    "process": "Process", "rule": "BusinessRule", "business_rule": "BusinessRule",
    "businessrule": "BusinessRule", "term": "Term",
    "table_node": "PhysicalTable", "tablenode": "PhysicalTable",
    "physical_table": "PhysicalTable", "physicaltable": "PhysicalTable",
    "column": "Field", "field": "Field", "action": "Action", "event": "Event", "status": "Status",
    "dimension_derived_rule": "DimensionDerivedRule", "dimensionderivedrule": "DimensionDerivedRule",
    "relation": "EntityRelation", "entity_relation": "EntityRelation", "entityrelation": "EntityRelation",
    "meta_relation": "MetaRelation", "metarelation": "MetaRelation",
}


def _remote_graph_type(value: str, code: str) -> str:
    normalized = re.sub(r"[^a-z_]", "", str(value or "").lower())
    if normalized in _REMOTE_GRAPH_TYPES:
        return _REMOTE_GRAPH_TYPES[normalized]
    upper = str(code or "").upper()
    prefixes = (
        ("MREL", "MetaRelation"), ("TERM", "Term"), ("RULE", "BusinessRule"),
        ("PROC", "Process"), ("ACT", "Activity"), ("DIM", "Dimension"),
        ("COL", "Field"), ("PT", "PhysicalTable"), ("ER", "EntityRelation"),
        ("BO", "BusinessObject"), ("LE", "LogicalEntity"),
        ("AT", "BusinessAttribute"), ("M", "Indicator"),
        ("D", "Dimension"), ("AC", "Activity"), ("P", "Process"),
        ("R", "BusinessRule"), ("T", "Term"),
    )
    return next((kind for prefix, kind in prefixes if upper.startswith(prefix)), "Unknown")


def _local_visual_subgraph(store: OntologyStore, code: str, strategy: str) -> dict[str, Any]:
    """Local-workbook equivalent of the remote visual graph contract."""
    graph, _ = build_graph(store)
    if code not in graph:
        raise HTTPException(404, f"未找到本体实体 {code}")
    undirected = graph.to_undirected()
    kind = str(graph.nodes[code].get("kind") or "unknown")
    preferred = (
        ("indicator", "business_object")
        if kind in {"term", "dimension"} else ("business_object", "indicator")
    )
    lengths = dict(__import__("networkx").single_source_shortest_path_length(undirected, code, cutoff=5))
    ranked = sorted(
        (distance, preferred.index(str(graph.nodes[node].get("kind"))), node)
        for node, distance in lengths.items()
        if str(graph.nodes[node].get("kind")) in preferred
    )
    anchor_code = ranked[0][2] if ranked else code
    radius = 5 if str(strategy).lower() == "expand" else 3
    selected = set(__import__("networkx").single_source_shortest_path_length(
        undirected, anchor_code, cutoff=radius,
    ))
    selected.add(code)
    selected = set(sorted(selected)[:260])
    nodes = []
    for node in sorted(selected):
        attrs = dict(graph.nodes[node])
        nodes.append({
            "id": node, "code": node, "name": attrs.get("name") or node,
            "type": attrs.get("kind") or "unknown", "properties": attrs,
            "focus": node == code, "anchor": node == anchor_code,
        })
    links = []
    for index, (source, target, edge_key, attrs) in enumerate(graph.edges(keys=True, data=True)):
        if source in selected and target in selected:
            links.append({
                "id": str(edge_key or index), "source": source, "target": target,
                "relationType": attrs.get("rel") or attrs.get("kind") or "RELATED",
                "directed": True, "synthetic": False, "properties": dict(attrs),
            })
    anchor_attrs = graph.nodes[anchor_code]
    return {
        "strategy": "expand" if str(strategy).lower() == "expand" else "context",
        "focus": {"type": kind, "code": code},
        "anchor": {"type": anchor_attrs.get("kind"), "code": anchor_code,
                   "name": anchor_attrs.get("name") or anchor_code},
        "nodes": nodes, "links": links, "relations_available": True,
        "relation_error": "", "truncated": len(selected) >= 260,
    }


@app.post("/api/ontology/subgraph")
def ontology_subgraph(req: OntologySubgraphRequest) -> JSONResponse:
    """Global read-only GraphContext/GraphExpand visualization endpoint."""
    code = str(req.code or "").strip()
    if not code or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,63}", code):
        raise HTTPException(400, "本体编码无效")
    strategy = "expand" if req.strategy == "expand" else "context"
    source = _source_for_session(req.session_id)
    remote = source.remote_ontology
    if remote is not None:
        if req.repository_id and req.repository_id != remote.repository_id:
            raise HTTPException(409, "本体实体与当前会话选择的本体库不一致")
        try:
            payload = RemoteGraphRetriever(remote).visual_subgraph(
                _remote_graph_type(req.type, code), code, strategy=strategy,
            )
        except ValueError as exc:
            raise HTTPException(404, str(exc)) from exc
        except OntologyApiError as exc:
            raise HTTPException(502, f"本体子图查询失败: {exc}") from exc
        payload["repository_id"] = remote.repository_id
        payload["source"] = "remote"
        return JSONResponse(payload)
    if source.ontology_store is None:
        raise HTTPException(500, "本体源未加载")
    payload = _local_visual_subgraph(source.ontology_store, code, strategy)
    payload["repository_id"] = ""
    payload["source"] = "local"
    return JSONResponse(payload)


class SourcesUpdate(BaseModel):
    """Switch the active ontology / database source. Omit a field to keep it."""
    ontology: Optional[str] = None   # xlsx filename, relative to cwd
    database: Optional[str] = None   # .db, generic Doris, or paired remote Doris value
    # Doris connection params (used when database == DORIS_SOURCE_VALUE)
    doris_jdbc_url: Optional[str] = None
    doris_api_url: Optional[str] = None
    doris_driver: Optional[str] = None
    doris_username: Optional[str] = None
    doris_password: Optional[str] = None
    doris_database: Optional[str] = None
    # Ontology retrieval mode ("semantic" | "graph") + an optional local graph
    # file. Remote graph mode is backed by the active remote repository API and
    # does not expose or consume this field.
    retrieval_mode: Optional[str] = None
    graph: Optional[str] = None
    session_id: Optional[str] = None


class GraphBuildRequest(BaseModel):
    """Build a NetworkX graph library (.graphml) from an ontology xlsx."""
    ontology: str  # xlsx filename, relative to cwd


class ReportComposeBlock(BaseModel):
    """One dashboard content block fed to the report-compose LLM call."""
    idx: int
    kind: str = "text"          # "text" | "table" | "chart"
    title: str = ""
    content: str = ""


class ReportComposeRequest(BaseModel):
    blocks: List[ReportComposeBlock] = Field(default_factory=list)


def _project_root() -> Path:
    # Prefer the cwd configured at startup; fall back to repo root inferred from this file.
    if STATE.cwd:
        return Path(STATE.cwd)
    return Path(__file__).resolve().parents[2]


def _html_page(filename: str) -> Path:
    """Return a standalone page from the project's consolidated HTML folder."""
    return _project_root() / HTML_DIR / filename


def _cwd_file(name: str, *, label: str) -> Path:
    """Resolve a user-selected working-directory file without path escape."""
    root = Path(STATE.cwd).resolve()
    requested = Path(name)
    suffix = requested.suffix.lower()
    legacy_dir = (
        SPREADSHEETS_DIR if suffix in {".xlsx", ".xls"}
        else DATABASES_DIR if suffix == ".db"
        else GRAPHS_DIR if suffix in {Path(pat).suffix for pat in GRAPH_PATTERNS}
        else None
    )
    shared = (legacy_dir,) if legacy_dir is not None else ()
    configured_workbook = os.environ.get("WORKBENCH_LOCAL_ONTOLOGY_PATH", "").strip()
    if suffix == ".xlsx" and configured_workbook and (root / requested).absolute() == (root / configured_workbook).absolute():
        shared += (WORKBENCH_LOCAL_DIR,)
    try:
        candidate = project_source_file(root, requested, shared_directories=shared)
        # Accept basename-only values saved before the dataset subdirectories.
        if not candidate.exists() and requested.parent == Path(".") and legacy_dir is not None:
            migrated = project_source_file(root, legacy_dir / candidate.name, shared_directories=shared)
            if migrated.is_file():
                return migrated
    except ValueError as exc:
        raise HTTPException(400, f"{label}路径无效") from exc
    return candidate


def _cwd_relative_value(path: str) -> str:
    """Represent a configured source relative to cwd when it lives in-project."""
    if not path:
        return ""
    try:
        return Path(os.path.abspath(path)).relative_to(Path(STATE.cwd).resolve()).as_posix()
    except ValueError:
        return os.path.basename(path)


def _no_cache_file(path: Path) -> FileResponse:
    return FileResponse(
        path,
        headers={
            "Cache-Control": "no-store, no-cache, must-revalidate, max-age=0",
            "Pragma": "no-cache",
            "Expires": "0",
        },
    )


_WORKBENCH_INDEX_TEMPLATE = STATIC_DIR / "index.html"
_APP_ROOT_PATH_TOKEN = "@@APP_ROOT_PATH@@"


def _account_script() -> str:
    return f'<script src="{APP_ROOT_PATH}/static/mal-account.js"></script>'


def _render_workbench_index() -> str:
    """Render the workbench shell with the configured external base path.

    The committed index.html uses a single @@APP_ROOT_PATH@@ token for every
    browser-facing asset URL.  Replacing the token is deterministic templating
    (never a global response rewrite), and the same template keeps working at
    the site root when APP_ROOT_PATH is empty.  A JSON-safe runtime config block
    is injected so the frontend helper builds all other URLs from one source.
    """
    template = _WORKBENCH_INDEX_TEMPLATE.read_text(encoding="utf-8")
    html = template.replace(_APP_ROOT_PATH_TOKEN, APP_ROOT_PATH)
    runtime_config = (
        '<script id="app-root-path-config">'
        "window.APP_ROOT_PATH = "
        + json.dumps(APP_ROOT_PATH)
        + ";</script>"
    )
    return html.replace("</head>", runtime_config + _account_script() + "</head>", 1)


_WORKBENCH_LEGACY_TEMPLATE = STATIC_DIR / "workbench-legacy" / "index.html"


def _render_workbench_legacy_index() -> str:
    """Render the restored demo2-era workbench (commit 07ac670) as history.

    The page is kept byte-faithful to what demo2 served: its own bundle/CSS live
    under ``vendor/antd-legacy`` and the historical ``?v=127/162`` strings stay
    frozen, because this entry is a regression reference, not a live product.
    """
    template = _WORKBENCH_LEGACY_TEMPLATE.read_text(encoding="utf-8")
    html = template.replace(_APP_ROOT_PATH_TOKEN, APP_ROOT_PATH)
    runtime_config = (
        '<script id="app-root-path-config">'
        "window.APP_ROOT_PATH = "
        + json.dumps(APP_ROOT_PATH)
        + ";</script>"
    )
    return html.replace("</head>", runtime_config + _account_script() + "</head>", 1)


def _legacy_workbench_response() -> HTMLResponse:
    return HTMLResponse(
        content=_render_workbench_legacy_index(),
        headers=dict(_NO_STORE_HEADERS),
    )


def _workbench_response() -> HTMLResponse:
    """Serve the legacy Pro UI workbench for explicit fallback."""
    return HTMLResponse(
        content=_render_workbench_index(),
        headers={
            "Cache-Control": "no-store, no-cache, must-revalidate, max-age=0",
            "Pragma": "no-cache",
            "Expires": "0",
        },
    )


@app.get("/")
def index() -> HTMLResponse:
    # The application root is the primary entry point and serves the standalone
    # workbench directly: no redirect, so the browser address bar keeps the
    # configured external base path (e.g. /api/ontology-agentic-analytics).
    # The role dashboard remains directly available at /dashboard.html.
    return _agentkit_workbench_response()


@app.get("/healthz")
@app.get("/health")
def healthz() -> JSONResponse:
    """统一健康检查接口（liveness/readiness），不依赖且不触发任何 LLM 调用。

    - `/healthz` 为统一健康检查入口，`/health` 为等价别名；
    - 未完成配置时返回 503；就绪返回 200；
    - 响应字段固定：`ok`/`status`/`app`/`name`/`version`/`port`/
      `uptime_seconds`/`configured`/`llm_call`/`dependencies`。
    - 不回吐机器主机名或其它主机指纹：`/healthz` 是匿名端点，实例标识不应
      从这里泄露（docs/specs/anonymous-read-surface-hardening.md §2.2/§3.1）。
    """
    ontology_ready = (
        STATE.remote_ontology is not None
        if STATE.ontology_backend in {"production", "remote"}
        else STATE.ontology_store is not None
    )
    agent_ready = bool(STATE.agent_def)
    store_ready = bool(STATE.conversation_store)
    ready = agent_ready and ontology_ready and store_ready
    return JSONResponse(
        {
            "ok": ready,
            "status": "ok" if ready else "not_ready",
            "app": APP_NAME,
            "name": APP_DISPLAY_NAME,
            "version": APP_VERSION,
            "port": APP_PORT,
            "uptime_seconds": int(time.monotonic() - APP_STARTED_AT),
            "configured": ready,
            "llm_call": False,
            "dependencies": {
                "agent": agent_ready,
                "ontology": ontology_ready,
                "conversation_store": store_ready,
            },
            "coordination": {
                "status": STATE.coordination_health.get("status", "local"),
                "effective_mode": STATE.coordination_health.get("effective_mode", "local"),
            },
        },
        status_code=200 if ready else 503,
    )


@app.get("/ceo_dashboard_standalone.html")
def ceo_dashboard_standalone_page() -> FileResponse:
    return _no_cache_file(_html_page("ceo_dashboard_standalone.html"))


@app.get("/ceo_cockpit.html")
def ceo_cockpit_page() -> FileResponse:
    return FileResponse(_html_page("ceo_cockpit.html"))


@app.get("/dashboard.html")
def role_dashboard_page() -> FileResponse:
    return _no_cache_file(_html_page("dashboard.html"))


@app.get("/asset_overdue_inventory.html")
def asset_overdue_inventory_page() -> FileResponse:
    return FileResponse(_html_page("asset_overdue_inventory.html"))


@app.get("/ceo_dashboard.html")
def ceo_dashboard_page() -> FileResponse:
    return _no_cache_file(_html_page("ceo_dashboard.html"))


@app.get("/new_analysis_nav_chat_board.html")
def analysis_nav_prototype_page() -> FileResponse:
    return _no_cache_file(_html_page("new_analysis_nav_chat_board.html"))


_ASSISTANT_ASSET_DIR = STATIC_DIR / "vendor" / "agentkit"


def _assistant_asset_version(name: str) -> str:
    try:
        stat = (_ASSISTANT_ASSET_DIR / name).stat()
        return f"{int(stat.st_mtime)}-{stat.st_size}"
    except OSError:
        return "0"


def _assistant_ui_mode() -> str:
    """Server-side switch: the full AgentKit assistant (default) or legacy page."""
    value = os.environ.get("WORKBENCH_ASSISTANT_UI", "agentkit").strip().lower()
    return "legacy" if value == "legacy" else "agentkit"


def _render_agentkit_assistant_index(surface: Literal["assistant", "sessions"] = "assistant") -> str:
    root = APP_ROOT_PATH
    js = f"{root}/static/vendor/agentkit/workbench-assistant.js?v={_assistant_asset_version('workbench-assistant.js')}"
    css = f"{root}/static/vendor/agentkit/workbench-assistant.css?v={_assistant_asset_version('workbench-assistant.css')}"
    title = "储小策对话" if surface == "sessions" else "储小策智能助手"
    return f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="app-root" content="{root}">
  <title>{title}</title>
  <link rel="stylesheet" href="{css}">
  <script>window.APP_ROOT_PATH = {json.dumps(root)};</script>
  {_account_script()}
</head>
<body class="ak-page">
  <div id="agentkit-root" data-app-version="{APP_VERSION}" data-a360="{surface}" aria-busy="true"></div>
  <script src="{js}"></script>
</body>
</html>
"""


@app.get("/cockpit/assistant")
def cockpit_assistant() -> HTMLResponse:
    return HTMLResponse(content=_render_agentkit_assistant_index(), headers=_NO_STORE_HEADERS)


@app.get("/cockpit/assistant/sessions")
def cockpit_assistant_sessions() -> HTMLResponse:
    return HTMLResponse(content=_render_agentkit_assistant_index("sessions"), headers=_NO_STORE_HEADERS)


@app.get("/workbench")
def workbench(request: Request) -> HTMLResponse:
    # Previously shared links keep opening the full assistant.
    if request.query_params.get("a360") == "assistant":
        if _assistant_ui_mode() == "legacy":
            return _legacy_workbench_response()
        return cockpit_assistant()
    return _agentkit_workbench_response()


@app.get("/workbench-legacy")
def workbench_legacy() -> HTMLResponse:
    """Historical demo2-era workbench, restored from git commit 07ac670."""
    return _legacy_workbench_response()


_NO_STORE_HEADERS = {
    "Cache-Control": "no-store, no-cache, must-revalidate, max-age=0",
    "Pragma": "no-cache",
    "Expires": "0",
}


def _asset_version(directory: Path, name: str) -> str:
    """Cache-bust one built asset by its mtime (never a frozen ?v= constant)."""
    try:
        return str(int((directory / name).stat().st_mtime))
    except OSError:
        return "1"


def _render_workbench_agentkit_index() -> str:
    """Render the AgentKit workbench shell.

    Same templating contract as the Pro UI workbench: one @@APP_ROOT_PATH@@
    token for every browser-facing URL, plus mtime-versioned asset URLs so a
    deployment invalidates exactly the files that changed (spec §2, §2.1).
    """
    template = (STATIC_DIR / "agentkit" / "index.html").read_text(encoding="utf-8")
    html = template.replace(_APP_ROOT_PATH_TOKEN, APP_ROOT_PATH).replace("@@APP_VERSION@@", APP_VERSION)
    assets = STATIC_DIR / "vendor" / "agentkit"
    html = html.replace(
        "@@AGENTKIT_JS_VERSION@@", _asset_version(assets, "workbench-agentkit.js"),
    )
    html = html.replace(
        "@@AGENTKIT_CSS_VERSION@@", _asset_version(assets, "workbench-agentkit.css"),
    )
    runtime_config = (
        '<script id="app-root-path-config">'
        "window.APP_ROOT_PATH = "
        + json.dumps(APP_ROOT_PATH)
        + ";</script>"
    )
    return html.replace("</head>", runtime_config + _account_script() + "</head>", 1)


def _agentkit_workbench_response() -> HTMLResponse:
    return HTMLResponse(
        content=_render_workbench_agentkit_index(),
        headers=dict(_NO_STORE_HEADERS),
    )


@app.get("/workbench-agentkit")
def workbench_agentkit() -> HTMLResponse:
    """Explicit AgentKit alias also used by V6.1 host embeds."""
    return _agentkit_workbench_response()


app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.get("/api/ontology/last-errors")
def ontology_last_errors() -> JSONResponse:
    """Diagnostics: recent failed calls to the remote ontology platform."""
    from ..ontology.remote import recent_errors
    return JSONResponse({"errors": recent_errors()})


@app.get("/api/ontology/element-types")
def ontology_element_types() -> JSONResponse:
    """Read the platform meta-model's element types (verification aid)."""
    client = STATE.remote_ontology
    if client is None:
        raise HTTPException(400, "当前为本地本体模式，没有平台类型目录")
    try:
        items = client.list_meta_elements()
    except OntologyApiError as exc:
        raise HTTPException(502, str(exc)) from exc
    return JSONResponse({
        "source": "platform",
        "repository_id": client.repository_id,
        "types": [
            {"code": item.get("code") or "", "name": item.get("name") or "",
             "label": item.get("label") or "", "graph_object_type": item.get("graphObjectType") or "",
             "pg_table": item.get("pgTableName") or ""}
            for item in items
        ],
    })


@app.get("/api/meta")
def get_meta(session_id: str = "") -> JSONResponse:
    source = _source_for_session(session_id)
    if not STATE.agent_def or source.ontology_store is None:
        raise HTTPException(500, "Server not configured")
    agent = STATE.agent_def
    cfg = get_llm_config()
    reg = get_agent_def_registry()
    report_agent = reg.get(REPORT_AGENT_NAME)
    return JSONResponse({
        "agent": {
            "name": agent.name,
            "description": agent.description,
            "model": agent.model,
            "tools": agent.tools or [],
            "welcome_message": agent.welcome_message,
        },
        "report_agent": ({
            "name": report_agent.name,
            "description": report_agent.description,
            "model": report_agent.model,
            "welcome_message": report_agent.welcome_message,
        } if report_agent else None),
        "report_parser": parser_availability(),
        "ontology_stats": _remote_ontology_stats(source.remote_ontology) if source.remote_ontology else source.ontology_store.stats(),
        "db_path": os.path.basename(source.db_path),
        "cwd": STATE.cwd,
        "ontology_backend": "production" if source.ontology_backend == "remote" else source.ontology_backend,
        "ontology_service": {
            "configured": source.remote_ontology is not None,
            "base_url": source.remote_ontology.base_url if source.remote_ontology else "",
            "repository_id": source.remote_ontology.repository_id if source.remote_ontology else "",
        },
        "llm": {
            "models": list_models(),
            "current": cfg.to_dict(),
            "api_keys": get_api_key_status(),
        },
    })


def _remote_ontology_stats(client: RemoteOntologyClient) -> dict[str, int]:
    now = time.monotonic()
    cached = getattr(mal_account.cache_for(client), "_stats_cache", None)
    if cached and now - cached[0] <= client.cache_ttl:
        return dict(cached[1])
    stats: dict[str, int] = {}
    for type_name in (
        "Term", "BusinessObject", "LogicalEntity", "BusinessAttribute",
        "Indicator", "Dimension", "Rule", "TableNode", "Column",
    ):
        try:
            data = client.script_query("sql", f"SELECT count(*) AS count FROM {type_name}")
            rows = [row for result in data.get("results") or [] for row in result.get("rows") or []]
            value = (rows[0].get("count") if rows else 0) or 0
            stats[type_name] = int(_scalar_remote_value(value))
        except (OntologyApiError, TypeError, ValueError):
            stats[type_name] = 0
    mal_account.cache_for(client)._stats_cache = (now, dict(stats))
    return stats


def _scalar_remote_value(value: Any) -> Any:
    while isinstance(value, list) and len(value) == 1:
        value = value[0]
    if isinstance(value, dict) and set(value) == {"value"}:
        return _scalar_remote_value(value["value"])
    return value


@app.get("/api/config")
def get_config_endpoint() -> JSONResponse:
    cfg = get_llm_config()
    return JSONResponse({
        "models": list_models(),
        "current": cfg.to_dict(),
        "api_keys": get_api_key_status(),
    })


@app.put("/api/config")
def put_config_endpoint(req: ConfigUpdate) -> JSONResponse:
    cfg = get_llm_config()
    try:
        cfg.update(
            model_key=req.model_key,
            max_tokens=req.max_tokens,
            temperature=req.temperature,
            thinking=req.thinking,
        )
    except ValueError as e:
        raise HTTPException(400, str(e))

    # API keys: only act when the field was present in the request body
    # (Optional[str] = None means "not sent"; empty string means "clear it").
    payload = req.model_dump(exclude_unset=True)
    try:
        if "anthropic_api_key" in payload:
            set_api_key("anthropic", payload["anthropic_api_key"])
        if "qwen_api_key" in payload:
            set_api_key("qwen", payload["qwen_api_key"])
        if "deepseek_api_key" in payload:
            set_api_key("deepseek", payload["deepseek_api_key"])
        if "team_api_key" in payload:
            set_api_key("team", payload["team_api_key"])
    except ValueError as e:
        raise HTTPException(400, str(e))

    return JSONResponse({
        "models": list_models(),
        "current": cfg.to_dict(),
        "api_keys": get_api_key_status(),
    })


_PLATFORM_CATALOG_CACHE: dict[str, tuple[float, list[dict[str, Any]]]] = {}
_PLATFORM_CATALOG_TTL = 60.0


def _platform_catalog_client() -> Optional[RemoteOntologyClient]:
    """A platform client even when the active session is a local Excel source.

    Settings must be able to switch local → 本体平台; that needs the platform
    repository catalog, which used to be fetched only when the session already
    was remote. Returns None when the environment has no platform base URL.
    """
    if not os.environ.get("ONTOLOGY_BASE_URL", "").strip():
        return None
    try:
        return RemoteOntologyClient.from_env()
    except Exception:  # invalid/partial platform env must not break settings
        return None


def _platform_repositories(client: RemoteOntologyClient) -> list[dict[str, Any]]:
    key = f"{getattr(client, 'base_url', '')}:{getattr(client, 'repository_id', '')}"
    if mal_account.account():
        return _remote_repository_catalog(client)
    cached = _PLATFORM_CATALOG_CACHE.get(key)
    if cached is not None and time.monotonic() - cached[0] < _PLATFORM_CATALOG_TTL:
        return list(cached[1])
    try:
        repositories = _remote_repository_catalog(client)
    except Exception:
        # A dead manager must not make every settings open wait for the timeout;
        # remember the failure for the same cooldown window.
        _PLATFORM_CATALOG_CACHE[key] = (time.monotonic(), [])
        raise
    _PLATFORM_CATALOG_CACHE[key] = (time.monotonic(), list(repositories))
    return repositories


def _remote_repository_catalog(client: RemoteOntologyClient) -> list[dict[str, Any]]:
    """Return the complete remote catalog with stable paired source values."""
    repositories: list[dict[str, Any]] = []
    page = 1
    seen_ids: set[str] = set()
    while page <= 100:
        listing = client.list_repositories(page=page, size=100)
        items = listing.get("items") if isinstance(listing, dict) else []
        if not isinstance(items, list) or not items:
            break
        for item in items:
            if not isinstance(item, dict) or item.get("id") is None:
                continue
            repository_id = str(item["id"])
            if repository_id in seen_ids:
                continue
            seen_ids.add(repository_id)
            # The repository manager currently returns `currentDatabase`;
            # older deployments called the same paired source field
            # `dorisDatabase`. Accept both without hard-coding a business DB.
            database = str(item.get("dorisDatabase") or item.get("currentDatabase") or "").strip()
            meta_database = str(
                item.get("metaDatabase") or item.get("arcadedbMetaDatabase") or ""
            ).strip()
            knowledge_database = str(
                item.get("knowledgeDatabase") or item.get("arcadedbKnowledgeDatabase") or ""
            ).strip()
            repositories.append({
                "id": repository_id,
                "name": str(item.get("name") or f"本体库 {repository_id}"),
                "description": str(item.get("description") or ""),
                "dorisDatabase": database,
                "metaDatabase": meta_database,
                "knowledgeDatabase": knowledge_database,
                "namespace": str(item.get("namespaceCode") or item.get("namespace") or "").strip(),
                # CDC topic prefix: only the detail endpoint knows it. The list
                # value wins when the listing already carries one, otherwise the
                # detail overlay below fills it in; unset stays an empty string.
                "cdcTopicPrefix": str(item.get("cdcTopicPrefix") or "").strip(),
                "value": f"{REMOTE_ONTOLOGY_PREFIX}{repository_id}",
                "databaseValue": f"{REMOTE_DORIS_PREFIX}{repository_id}" if database else "",
            })
        total = int(listing.get("total") or 0) if isinstance(listing, dict) else 0
        if (total and len(repositories) >= total) or (not total and len(items) < 100):
            break
        page += 1
    _apply_active_repository_detail(client, repositories)
    return repositories


def _repository_detail_row(client: RemoteOntologyClient) -> dict[str, Any]:
    """Fetch the active repository detail row; never make the catalog fail.

    Detail availability is expressed separately from catalog availability: a
    failing (or missing) detail endpoint keeps the listing values.
    """
    fetch = getattr(client, "repository_info", None)
    if not callable(fetch):
        return {}
    try:
        row = fetch()
    except OntologyApiError as exc:
        logger.warning("ontology repository detail unavailable: %s", exc)
        return {}
    return row if isinstance(row, dict) else {}


def _apply_active_repository_detail(
    client: RemoteOntologyClient, repositories: list[dict[str, Any]]
) -> None:
    """Overlay the active repository's detail row onto its own catalog entry."""
    active_id = str(getattr(client, "repository_id", "") or "").strip()
    if not active_id or not repositories:
        return
    entry = next((item for item in repositories if str(item.get("id")) == active_id), None)
    if entry is None:
        return
    row = _repository_detail_row(client)
    if not row:
        return

    def detail_text(*names: str) -> str:
        for name in names:
            value = row.get(name)
            if value not in (None, ""):
                return str(value).strip()
        return ""

    database = detail_text("dorisDatabase", "currentDatabase")
    if database:
        entry["dorisDatabase"] = database
        entry["databaseValue"] = f"{REMOTE_DORIS_PREFIX}{entry['id']}"
    for entry_field, names in (
        ("metaDatabase", ("metaDatabase", "arcadedbMetaDatabase")),
        ("knowledgeDatabase", ("knowledgeDatabase", "arcadedbKnowledgeDatabase")),
        ("name", ("name",)),
        ("description", ("description",)),
        ("namespace", ("namespaceCode", "namespace")),
    ):
        value = detail_text(*names)
        if value:
            entry[entry_field] = value
    prefix = detail_text("cdcTopicPrefix")
    if prefix and not entry.get("cdcTopicPrefix"):
        entry["cdcTopicPrefix"] = prefix


_SOURCE_CONTEXT_FIELDS = (
    "ontology_store", "remote_ontology", "ontology_backend", "ontology_namespace", "ontology_path",
    "db_path", "use_doris", "doris_jdbc_url", "doris_driver",
    "doris_username", "doris_password", "doris_database", "doris_api_url",
    "retrieval_mode", "graph_path", "remote_catalog_error", "remote_catalog_last_attempt",
)


def _session_key(session_id: Optional[str]) -> str:
    raw = str(session_id or "").strip()
    owner = mal_account.account()
    if not owner:
        if raw.startswith(("mal:", "mal-tenant:")):
            raise HTTPException(400, "无效的会话 ID")
        return raw[:128]
    tenant = mal_account.tenant_id()
    prefix = f"mal:{owner}:" if not tenant else f"mal-tenant:{tenant.encode().hex()}:{owner}:"
    # Some helpers pass an already normalized key, others pass the public ID.
    return prefix + raw.removeprefix(prefix)[:128]


def _snapshot_source(source: Any = None) -> SimpleNamespace:
    source = source or STATE
    return SimpleNamespace(**{
        name: getattr(source, name) for name in _SOURCE_CONTEXT_FIELDS
    })


def _source_for_session(session_id: Optional[str]) -> Any:
    key = _session_key(session_id)
    if not key:
        return STATE
    with STATE.registry_lock:
        source = STATE.source_contexts.get(key)
        if source is None:
            source = _snapshot_source()
            STATE.source_contexts[key] = source
        return source


# ---------------------------------------------------------------------------
# Phase-1 concurrency helpers (registry / turn guard / admission / generation)
# ---------------------------------------------------------------------------

# Event types that carry a turn_id.  Older clients simply ignore unknown
# fields, so annotating every user-visible event stays backward compatible.
_TURN_EVENT_TYPES = {
    "user_message", "iteration_start", "llm_request", "llm_response",
    "text_delta", "thinking_delta", "tool_result", "tool_start", "tool_use",
    "tool_input", "status", "done", "error", "answer_blocked",
    "session_superseded", "claim_context", "answer_validation",
    "user_choice_resolved", "user_choice_requested",
    "awaiting_user_choice", "action_repair", "delivery_incomplete",
    "action_recommendations", "sop_progress", "recovery_state",
    "cognitive_policy",
}


def _slot_key(mode: str, key: str) -> str:
    """Registry key for the per-session turn slot (mode + session id)."""
    return f"{mode}:{key}"


def _principal_for(session_id: Optional[str]) -> RequestPrincipal:
    """Phase-1 identity: session_id only.  user_id/tenant_id come later."""
    return RequestPrincipal(session_id=str(session_id or "").strip()[:128])


def _busy_response(session_id: str) -> JSONResponse:
    return JSONResponse(status_code=409, content={
        "error": {"code": "SESSION_BUSY", "message": "当前会话仍在生成，请等待完成或取消"},
        "code": "SESSION_BUSY",
        "message": "当前会话仍在生成，请等待完成或取消",
        "session_id": session_id,
        "retryable": True,
    })


def _admission_response(exc: AdmissionRejected, session_id: str) -> JSONResponse:
    headers = {}
    if exc.retry_after is not None:
        headers["Retry-After"] = str(max(1, int(exc.retry_after)))
    return JSONResponse(
        status_code=429,
        content={
            "error": {"code": exc.code, "message": exc.message},
            "code": exc.code,
            "message": exc.message,
            "session_id": session_id,
            "retryable": exc.retry_after is not None,
        },
        headers=headers,
    )


def _superseded_response(session_id: str) -> JSONResponse:
    return JSONResponse(status_code=409, content={
        "error": {"code": "TURN_SUPERSEDED", "message": "会话已被重建，请刷新后重试"},
        "code": "TURN_SUPERSEDED",
        "message": "会话已被重建，请刷新后重试",
        "session_id": session_id,
        "retryable": True,
    })


def _next_turn_id() -> str:
    with STATE.registry_lock:
        STATE.turn_counter += 1
        return f"t{STATE.turn_counter:06d}-{uuid.uuid4().hex[:8]}"


def _begin_turn(
    mode: str,
    session_id: Optional[str],
    *, cancel_event: Optional[threading.Event] = None,
    principal_session_id: Optional[str] = None,
) -> tuple[SessionSlot, TurnLease, str, Any, threading.Event]:
    """Acquire the per-session turn slot + the global admission ticket.

    Order matters: the same-session 409 check runs FIRST (never queue a turn
    that would immediately 409), then global admission.  Raises HTTPException
    whose detail is the exact JSON body (error/code/message/session_id/
    retryable) for 409/429; endpoints map it back to a JSONResponse.

    Returns ``(slot, lease, turn_id, ticket, cancel)``.  The lease is the
    turn's single-use ownership token; the cancel event is shared by the
    admission wait and the SSE stream so a cancelled/superseded turn stops
    promptly everywhere.  The SAME event is bound to the lease atomically at
    ``try_acquire`` time — there is no window in which a queued request waits
    on a different event than the one a reset/restore/activate/source-switch
    would set.
    """
    key = _session_key(session_id)
    slot = STATE.session_slots.ensure(_slot_key(mode, key))
    cancel = cancel_event if cancel_event is not None else threading.Event()
    lease = slot.try_acquire(
        cancel_event=cancel,
        lease_ttl_seconds=STATE.coordination_lease_ttl_seconds,
    )
    if lease is None:
        resp = _busy_response(str(session_id or ""))
        raise HTTPException(status_code=409, detail=json.loads(resp.body))
    principal = _principal_for(principal_session_id or session_id)
    try:
        ticket = STATE.admission.acquire(principal, cancel_event=cancel)
    except AdmissionRejected as exc:
        slot.release_turn(lease)
        resp = _admission_response(exc, str(session_id or ""))
        raise HTTPException(
            status_code=429,
            detail=json.loads(resp.body),
            headers=dict(resp.headers),
        )
    # Re-check supersession AFTER the admission grant: the slot may have been
    # reset/restored/activated/source-switched while this request sat in the
    # queue (or exactly as it was granted).  A stale request must release the
    # freshly granted ticket and its (now invalid) lease immediately — it must
    # never create a stream, call a provider or briefly occupy global active.
    if slot.is_superseded(lease, cancel):
        STATE.admission.release(ticket)
        slot.release_turn(lease)
        resp = _superseded_response(str(session_id or ""))
        raise HTTPException(status_code=409, detail=json.loads(resp.body))
    turn_id = _next_turn_id()
    return slot, lease, turn_id, ticket, cancel


def _turn_guard_json_response(exc: HTTPException) -> JSONResponse:
    """Map a turn-guard HTTPException back to its exact JSONResponse body."""
    if isinstance(exc.detail, dict) and exc.detail.get("code"):
        return JSONResponse(
            status_code=exc.status_code,
            content=exc.detail,
            headers=exc.headers or {},
        )
    raise exc


def _annotate_events(
    events: Any,
    *,
    turn_id: str,
    generation: int,
) -> Any:
    """Project browser events with ``turn_id`` and stamp
    ``generation`` on ``done`` (so the browser can stamp history saves).

    Release of the slot/admission ticket lives in ``_run_turn_stream``'s
    generator only — never release in two layers or a client disconnect
    (GeneratorExit) would double-decrement the admission counters.
    """
    for evt in events:
        if isinstance(evt, dict) and evt.get("type") == "render_enforce":
            continue
        if isinstance(evt, dict) and evt.get("type") in _TURN_EVENT_TYPES:
            evt = dict(evt)
            evt["turn_id"] = turn_id
            if evt.get("type") == "llm_request" and isinstance(evt.get("messages_snapshot"), list):
                evt["messages_snapshot"] = [
                    message for message in evt["messages_snapshot"] if not is_internal_user_message(message)
                ]
            if evt.get("type") == "done":
                evt["generation"] = generation
        yield evt


from contextlib import contextmanager


@contextmanager
def _turn_execution_scope(
    session: WebSession, slot: SessionSlot, lease: TurnLease,
    turn_id: str, ticket: Any, cancel: threading.Event,
):
    """Share chat/Cockpit ownership, heartbeat and cooperative cancellation.

    Runs on the consuming worker thread so source tools see the same cancel
    event. The owner releases the admission ticket and turn lease once.
    """
    heartbeat_guard = None
    try:
        slot.attach_cancel(lease, cancel)
        session._turn_ctx = TurnContext(slot, lease, cancel)
        set_current_cancel(cancel)
        heartbeat_guard = STATE.start_turn_heartbeat(slot, lease, cancel)
        yield
    finally:
        try:
            if heartbeat_guard is not None:
                heartbeat_guard.stop()
                heartbeat_guard.join(timeout=1.0)
        finally:
            clear_current_cancel()
            try:
                slot.release_turn(lease)
            finally:
                ticket.controller.release(ticket)


def _run_turn_stream(
    session: WebSession, events: Any, slot: SessionSlot, lease: TurnLease,
    turn_id: str, ticket: Any, cancel: Optional[threading.Event] = None,
) -> StreamingResponse:
    """Deliver SSE with the same lifecycle used by headless Cockpit tasks."""
    cancel=cancel if cancel is not None else threading.Event()
    slot.attach_cancel(lease,cancel)
    session._turn_ctx=TurnContext(slot,lease,cancel)
    def event_stream():
        with _turn_execution_scope(session,slot,lease,turn_id,ticket,cancel):
            try:
                for evt in _annotate_events(events,turn_id=turn_id,generation=lease.generation):
                    yield f"data: {json.dumps(evt,ensure_ascii=False)}\n\n"
            except GeneratorExit:
                cancel.set();raise
            except Exception as e:
                evt={"type":"session_superseded","turn_id":turn_id} if cancel.is_set() else {"type":"error","message":f"{type(e).__name__}: {e}","turn_id":turn_id}
                yield f"data: {json.dumps(evt,ensure_ascii=False)}\n\n"
    return StreamingResponse(event_stream(),media_type="text/event-stream",headers={"Cache-Control":"no-cache","Connection":"keep-alive","X-Accel-Buffering":"no"})


def _supersede_session(mode: str, key: str) -> None:
    """Cancel any running turn and invalidate its generation.

    Called by reset / restore / activate / source switch BEFORE the session
    registry is mutated, so the old turn can never write into the new state.
    """
    slot = STATE.session_slots.get(_slot_key(mode, key))
    if slot is not None:
        slot.bump_generation()


def _guard_mutation(mode: str, key: str) -> Optional[TurnLease]:
    """Claim the turn slot for a short non-streaming mutation (roles /
    report config).  Returns the lease or None when a turn is busy."""
    slot = STATE.session_slots.ensure(_slot_key(mode, key))
    return slot.try_acquire()


def _release_guard(mode: str, key: str, lease: Optional[TurnLease]) -> None:
    """Release a ``_guard_mutation`` lease (owner-validated, no-op if the
    slot already moved on)."""
    if lease is None:
        return
    slot = STATE.session_slots.get(_slot_key(mode, key))
    if slot is not None:
        slot.release_turn(lease)


def _reap_idle_sessions() -> None:
    """Lazy TTL / capacity reaping.  Only drops in-memory session objects —
    never history files, uploads, charts or logs."""
    try:
        limits = get_limits()
    except ValueError:
        return
    removed = STATE.session_slots.reap_idle(limits)
    if not removed:
        return
    with STATE.registry_lock:
        for slot_key in removed:
            mode, _, experimental_sid = slot_key.partition(":")
            if mode == "cockpit":
                continue
            if mode == EXPERIMENTAL_LANGGRAPH_MODE:
                STATE.experimental_sessions.pop(experimental_sid, None)
                STATE.experimental_source_contexts.pop(experimental_sid, None)
                continue
            sid = slot_key.split(":", 1)[1] if ":" in slot_key else slot_key
            STATE.sessions.pop(sid, None)
            STATE.report_sessions.pop(sid, None)
            STATE.report_ids_by_session.pop(sid, None)
            STATE.report_db_by_session.pop(sid, None)
            STATE.source_contexts.pop(sid, None)
            STATE.roles_by_session.pop(sid, None)
            if not sid:
                STATE.session = None
                STATE.report_session = None



def _source_binding_signature(source: Any) -> tuple[Any, ...]:
    remote = source.remote_ontology
    return (
        source.ontology_backend,
        remote.repository_id if remote else "",
        source.ontology_namespace,
        source.ontology_path,
        source.use_doris,
        source.db_path,
        source.doris_api_url,
        source.doris_jdbc_url,
        source.doris_driver,
        source.doris_username,
        source.doris_password,
        source.doris_database,
    )


@app.get("/api/sources")
def get_sources_endpoint(session_id: str = "") -> JSONResponse:
    """List selectable, paired ontology and database sources."""
    source = _source_for_session(session_id)
    cwd = Path(STATE.cwd).resolve()

    def _scan(directory: Path, pattern: str) -> list[str]:
        root = project_path(cwd, directory)
        options = []
        for path in root.glob(pattern):
            if not path.is_file() or path.name.startswith("~$"):
                continue
            try:
                selectable = project_source_file(cwd, path, shared_directories=(directory,))
            except ValueError:
                continue
            options.append(selectable.relative_to(cwd).as_posix())
        return sorted(options)

    # The local graph file remains visible as a read-only compatibility hint in
    # remote mode, but remote graph retrieval never consumes it.
    graph_options: list[str] = []
    for pat in GRAPH_PATTERNS:
        graph_options.extend(_scan(GRAPHS_DIR, pat))
    graph_options = sorted(set(graph_options))
    local_ontology_options = _scan(SPREADSHEETS_DIR, "*.xlsx")
    from ..workbench_pg import SOURCE_VALUE as PG_SOURCE, preset as pg_preset
    local_postgres = None
    try:
        pg_config, pg_workbook = pg_preset(cwd)
        workbook_value = pg_workbook.relative_to(cwd).as_posix()
        local_ontology_options.append(workbook_value)
        local_ontology_options = sorted(set(local_ontology_options))
        local_postgres = {
            "value": PG_SOURCE,
            "ontology": workbook_value,
            "label": f"PostgreSQL · {pg_config.schema}（本地 Excel 配对）",
        }
    except ValueError:
        pass
    # The production service exposes all selectable repositories through the
    # documented manager endpoint. Keep the local Excel entries as offline
    # fallbacks, and expose each remote repository by its stable id.
    remote_repositories: list[dict[str, Any]] = []
    platform_client = source.remote_ontology
    if platform_client is None:
        platform_client = _platform_catalog_client()
    if source.remote_ontology is not None:
        # Do not make every settings-page open wait for a dead manager
        # endpoint. Retry after a short cooldown so recovery is picked up
        # without requiring a process restart.
        catalog_retry_due = (
            not source.remote_catalog_error
            or time.monotonic() - source.remote_catalog_last_attempt >= 30
        )
        try:
            if catalog_retry_due:
                source.remote_catalog_last_attempt = time.monotonic()
                remote_repositories = _remote_repository_catalog(source.remote_ontology)
                source.remote_catalog_error = ""
                source.remote_catalog_last_attempt = 0.0
        except OntologyApiError as exc:
            # A manager outage must not make the active atomic source disappear
            # from either settings page. Keep the current pair selectable; new
            # repository switches remain unavailable until the catalog recovers.
            repository_id = source.remote_ontology.repository_id
            source.remote_catalog_error = source.remote_catalog_error or str(exc)
            remote_repositories = [{
                "id": repository_id,
                "name": f"本体库 {repository_id}（目录暂不可用）",
                "description": "",
                "dorisDatabase": source.doris_database,
                "namespace": source.ontology_namespace or source.remote_ontology.namespace,
                "value": f"{REMOTE_ONTOLOGY_PREFIX}{repository_id}",
                "databaseValue": f"{REMOTE_DORIS_PREFIX}{repository_id}",
            }]
        if not remote_repositories and source.remote_catalog_error:
            repository_id = source.remote_ontology.repository_id
            remote_repositories = [{
                "id": repository_id,
                "name": f"本体库 {repository_id}（目录暂不可用）",
                "description": "",
                "dorisDatabase": source.doris_database,
                "namespace": source.ontology_namespace or source.remote_ontology.namespace,
                "value": f"{REMOTE_ONTOLOGY_PREFIX}{repository_id}",
                "databaseValue": f"{REMOTE_DORIS_PREFIX}{repository_id}",
            }]
    elif platform_client is not None:
        # Local session with a configured platform: still offer the platform
        # repositories so the user can switch back to 本体平台.
        try:
            remote_repositories = _platform_repositories(platform_client)
        except OntologyApiError:
            remote_repositories = []
    platform_options = [repo["value"] for repo in remote_repositories]
    if not platform_options and (platform_client is not None or source.ontology_backend in {"production", "remote"}):
        platform_options.append(METAERP_ONTOLOGY_VALUE)
    ontology_options = local_ontology_options + platform_options
    ontology_active = (
        METAERP_ONTOLOGY_VALUE
        if source.ontology_backend in {"production", "remote"}
        else _cwd_relative_value(source.ontology_path)
    )
    if source.remote_ontology is not None:
        current_repo_value = f"{REMOTE_ONTOLOGY_PREFIX}{source.remote_ontology.repository_id}"
        if any(repo["value"] == current_repo_value for repo in remote_repositories):
            ontology_active = current_repo_value

    # Every managed remote repository declares exactly one Doris database.
    # Surface those pairs as first-class database choices; keep the generic
    # Doris value for backwards-compatible custom schemas.
    remote_db_options = [
        repo["databaseValue"] for repo in remote_repositories if repo["databaseValue"]
    ]
    local_db_options = _scan(DATABASES_DIR, "*.db")
    db_options = local_db_options + remote_db_options + [DORIS_SOURCE_VALUE]
    if local_postgres:
        db_options.append(PG_SOURCE)
    db_active = _cwd_relative_value(source.db_path)
    if source.use_doris:
        paired = next((
            repo for repo in remote_repositories
            if source.remote_ontology is not None
            and repo["id"] == source.remote_ontology.repository_id
            and repo["dorisDatabase"] == source.doris_database
        ), None)
        db_active = paired["databaseValue"] if paired else DORIS_SOURCE_VALUE
    return JSONResponse({
        "atomic_source": {
            "repository_id": source.remote_ontology.repository_id if source.remote_ontology else "",
            "namespace": source.ontology_namespace if source.remote_ontology else "",
            "doris_database": source.doris_database if source.remote_ontology else "",
        },
        "ontology": {
            "options": ontology_options,
            "active": ontology_active,
            "production": {
                "value": METAERP_ONTOLOGY_VALUE,
                "label": "MetaERP",
                "active": ontology_active == METAERP_ONTOLOGY_VALUE,
                "base_url": source.remote_ontology.base_url if source.remote_ontology else os.environ.get("ONTOLOGY_BASE_URL", ""),
                "repository_id": source.remote_ontology.repository_id if source.remote_ontology else os.environ.get("ONTOLOGY_REPOSITORY_ID", ""),
            },
            "remote_repositories": remote_repositories,
            "remote_status": {
                "available": not bool(source.remote_catalog_error),
                "message": source.remote_catalog_error,
            },
        },
        "database": {
            "options": db_options,
            "active": db_active,
            "remote_databases": remote_repositories,
            "local_postgres": local_postgres,
        },
        "retrieval": {
            "mode": source.retrieval_mode,
            "graph": {
                "options": graph_options,
                "active": _cwd_relative_value(source.graph_path) if source.graph_path else "",
            },
        },
        "doris": {
            "value": DORIS_SOURCE_VALUE,
            "active": source.use_doris,
            # Physical connection details never leave the server: an anonymous
            # reader only learns whether each value is configured.
            "api_url": _redacted_source_field(source.doris_api_url),
            "api_url_configured": bool(str(source.doris_api_url or "").strip()),
            "jdbc_url": _redacted_source_field(source.doris_jdbc_url),
            "jdbc_configured": bool(str(source.doris_jdbc_url or "").strip()),
            "driver": source.doris_driver,
            "username": _redacted_source_field(source.doris_username),
            "username_configured": bool(str(source.doris_username or "").strip()),
            # Never return the configured password to the browser.  A blank
            # optional value on PUT means "keep the existing password".
            "password": "",
            "database": source.doris_database,
        },
    }, headers={"Cache-Control": "no-store, no-cache, must-revalidate"})


@app.put("/api/sources")
def put_sources_endpoint(req: SourcesUpdate) -> JSONResponse:
    """Apply a source switch as one state transaction."""
    key = _session_key(req.session_id)
    source = _source_for_session(key)
    fields = list(_SOURCE_CONTEXT_FIELDS)
    if not key:
        fields.extend(("session", "report_session", "active_report_ids"))
    snapshot = {name: getattr(source, name) for name in fields}
    try:
        response = _put_sources_endpoint_impl(req, source, register_global=not key)
        changed = json.loads(response.body).get("changed") or []
        if key and changed:
            # The rebuilt sessions replace the old ones: cancel/invalidate any
            # running turns so stale requests cannot pollute the new binding.
            _supersede_session("data", key)
            _supersede_session("report", key)
            STATE.sessions.pop(key, None)
            STATE.report_sessions.pop(key, None)
            STATE.report_ids_by_session.pop(key, None)
            STATE.report_db_by_session.pop(key, None)
        return response
    except Exception:
        for name, value in snapshot.items():
            setattr(source, name, value)
        # Best-effort rebind; preserve the original validation error.
        try:
            if key:
                raise RuntimeError("session-local source does not use global registry")
            previous_doris = (
                _doris_http_conn(
                    snapshot["doris_api_url"],
                    snapshot["doris_database"],
                    snapshot["remote_ontology"],
                )
                if snapshot["use_doris"] else None
            )
            register_all(
                snapshot["ontology_store"],
                snapshot["db_path"],
                doris=previous_doris,
                remote_ontology=snapshot["remote_ontology"],
            )
        except Exception:
            pass
        raise


def _put_sources_endpoint_impl(
    req: SourcesUpdate,
    source: Any = None,
    *,
    register_global: bool = True,
) -> JSONResponse:
    """Switch the active ontology / database at runtime. Re-registers the
    BI tools against the new sources and resets sessions so the change
    takes effect on the next turn."""
    source = source or STATE
    from ..workbench_pg import SOURCE_VALUE as PG_SOURCE, preset as pg_preset, normalize_store
    pg_config = None
    leaving_pg = source.db_path == PG_SOURCE and not source.use_doris and bool(req.database and req.database != PG_SOURCE)
    if req.database == PG_SOURCE:
        try:
            pg_config, workbook = pg_preset(STATE.cwd)
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from exc
        # One fixed local pair, never a remote ontology + local PG mismatch.
        req = req.model_copy(update={"ontology": workbook.relative_to(Path(STATE.cwd).resolve()).as_posix()})
    elif leaving_pg and not req.ontology:
        # The live PG store may have schema aliases applied. A database-only
        # switch must reload the original workbook for the new executor.
        req = req.model_copy(update={"ontology": _cwd_relative_value(source.ontology_path)})
    # The settings page prefills the connection inputs with the placeholders
    # from ``GET /api/sources``.  Normalise them to "not provided" *before* any
    # URL/schema validation so an untouched form saves without side effects
    # (docs/specs/anonymous-read-surface-hardening.md §2.3).
    req.doris_jdbc_url = _unredact_source_field(req.doris_jdbc_url)
    req.doris_api_url = _unredact_source_field(req.doris_api_url)
    req.doris_username = _unredact_source_field(req.doris_username)
    binding_before = _source_binding_signature(source)
    cwd = Path(STATE.cwd)
    changed: list[str] = []

    def _mark(name: str) -> None:
        if name not in changed:
            changed.append(name)

    ontology_repo_id = ""
    if req.ontology and req.ontology.startswith(REMOTE_ONTOLOGY_PREFIX):
        ontology_repo_id = req.ontology[len(REMOTE_ONTOLOGY_PREFIX):].strip()
        if not ontology_repo_id:
            raise HTTPException(400, "本体库 ID 不能为空")

    database_repo_id = ""
    if req.database and req.database.startswith(REMOTE_DORIS_PREFIX):
        database_repo_id = req.database[len(REMOTE_DORIS_PREFIX):].strip()
        if not database_repo_id:
            raise HTTPException(400, "Doris 数据库对应的本体库 ID 不能为空")

    seed_remote = source.remote_ontology
    if (
        ontology_repo_id
        or database_repo_id
        or req.ontology in {METAERP_ONTOLOGY_VALUE, LEGACY_PRODUCTION_ONTOLOGY_VALUE}
    ):
        if seed_remote is None:
            try:
                seed_remote = RemoteOntologyClient.from_env()
            except ValueError as e:
                raise HTTPException(400, f"生产本体库配置无效: {e}") from e
        if req.ontology in {METAERP_ONTOLOGY_VALUE, LEGACY_PRODUCTION_ONTOLOGY_VALUE}:
            ontology_repo_id = seed_remote.repository_id

    if ontology_repo_id and database_repo_id and ontology_repo_id != database_repo_id:
        raise HTTPException(400, "本体库与数据库不属于同一数据源,请重新选择")

    paired_repo_id = database_repo_id or ontology_repo_id
    if paired_repo_id:
        assert seed_remote is not None
        same_remote_pair = (
            source.remote_ontology is not None
            and source.remote_ontology.repository_id == paired_repo_id
            and bool(source.ontology_namespace or source.remote_ontology.namespace)
            and bool(source.doris_database)
        )
        if same_remote_pair:
            # Re-saving settings, or changing only retrieval mode/API transport,
            # must keep working during a temporary manager-catalog outage. The
            # current context is already an authoritative, previously validated
            # atomic pair, so a new catalog lookup is unnecessary.
            repository = {
                "id": paired_repo_id,
                "name": f"本体库 {paired_repo_id}",
                "namespace": source.ontology_namespace or source.remote_ontology.namespace,
                "dorisDatabase": source.doris_database,
            }
        else:
            try:
                catalog = _remote_repository_catalog(seed_remote)
            except OntologyApiError as e:
                raise HTTPException(502, f"无法读取本体库与数据库映射: {e}") from e
            repository = next((item for item in catalog if item["id"] == paired_repo_id), None)
        if repository is None:
            raise HTTPException(400, f"未找到本体库 ID {paired_repo_id}")
        paired_database = repository["dorisDatabase"]
        if not paired_database:
            raise HTTPException(400, f"本体库 {repository['name']} 未配置 dorisDatabase")
        if not repository["namespace"]:
            raise HTTPException(400, f"本体库 {repository['name']} 未配置 namespaceCode")

        # The repository and its declared Doris database are one atomic source.
        # Selecting either side always updates both sides before tools are rebound.
        source.remote_ontology = RemoteOntologyClient(
            seed_remote.base_url,
            paired_repo_id,
            app_id=seed_remote.app_id,
            auth_token=seed_remote.auth_token,
            namespace=repository["namespace"],
            timeout=seed_remote.timeout,
        )
        source.ontology_backend = "production"
        source.ontology_namespace = repository["namespace"]
        api_url = (req.doris_api_url or source.doris_api_url or DEFAULT_DORIS_API_URL).strip()
        if not api_url.startswith(("http://", "https://")):
            raise HTTPException(400, "请填写 Doris HTTP API 地址(例如 http://host:30834/agent/doris/query)")
        try:
            _doris_http_conn(api_url, paired_database, source.remote_ontology)
        except ValueError as e:
            raise HTTPException(400, str(e)) from e
        source.doris_api_url = api_url
        source.doris_database = paired_database
        source.doris_jdbc_url = (req.doris_jdbc_url or source.doris_jdbc_url or "").strip()
        source.doris_driver = (req.doris_driver or source.doris_driver or DEFAULT_DORIS_DRIVER).strip()
        if req.doris_username is not None:
            source.doris_username = req.doris_username
        if req.doris_password is not None:
            source.doris_password = req.doris_password
        source.use_doris = True
        _mark("ontology")
        _mark("database")
    elif req.ontology:
        op = _cwd_file(req.ontology, label="本体文件")
        if not op.is_file():
            raise HTTPException(400, f"本体文件不存在: {req.ontology}")
        same_local = (
            source.remote_ontology is None
            and source.ontology_backend == "local"
            and Path(source.ontology_path).resolve() == op.resolve()
            and not leaving_pg
        )
        if not same_local:
            try:
                store = OntologyStore.from_xlsx(str(op))
            except Exception as e:  # surface load errors to the UI
                raise HTTPException(400, f"本体文件无法加载: {req.ontology} — {e}")
            source.ontology_store = store
            source.ontology_path = str(op)
            source.ontology_backend = "local"
            source.remote_ontology = None
            source.ontology_namespace = ""
            source.remote_catalog_error = ""
            source.remote_catalog_last_attempt = 0.0
            _mark("ontology")

    if not paired_repo_id and req.database == PG_SOURCE:
        if source.db_path != PG_SOURCE or source.use_doris or "ontology" in changed:
            source.db_path = PG_SOURCE
            source.use_doris = False
            source.ontology_store = normalize_store(source.ontology_store, pg_config.schema)
            _mark("database")
    elif not paired_repo_id and req.database == DORIS_SOURCE_VALUE:
        # Switch the SQL tools to the team's Doris HTTP query API.
        api_url = (req.doris_api_url or source.doris_api_url or DEFAULT_DORIS_API_URL).strip()
        jdbc = (req.doris_jdbc_url or source.doris_jdbc_url or "").strip()
        username = req.doris_username if req.doris_username is not None else source.doris_username
        password = req.doris_password if req.doris_password is not None else source.doris_password
        driver = (req.doris_driver or source.doris_driver or DEFAULT_DORIS_DRIVER).strip()
        database = (req.doris_database or source.doris_database or DEFAULT_DORIS_DATABASE).strip()
        if not api_url.startswith(("http://", "https://")):
            raise HTTPException(400, "请填写 Doris HTTP API 地址(例如 http://host:30834/agent/doris/query)")
        # Doris schema names are validated by DorisHttpConn before mutating
        # the global source state, so malformed input returns a clear 400
        # instead of a later metadata-query failure.
        try:
            _doris_http_conn(api_url, database)
        except ValueError as e:
            raise HTTPException(400, str(e)) from e
        source.doris_jdbc_url = jdbc
        source.doris_api_url = api_url
        source.doris_username = username
        source.doris_password = password
        source.doris_driver = driver
        source.doris_database = database
        source.use_doris = True
        _mark("database")
    elif not paired_repo_id and req.database:
        dp = _cwd_file(req.database, label="数据库文件")
        if not dp.is_file():
            raise HTTPException(400, f"数据库文件不存在: {req.database}")
        if source.use_doris or Path(source.db_path).resolve() != dp.resolve():
            source.db_path = str(dp)
            source.use_doris = False
            _mark("database")

    if not paired_repo_id and source.remote_ontology is not None and source.use_doris:
        # A remote repository is never allowed to drift onto a custom schema.
        # All normal remote switches took the paired branch above; reaching
        # this check with a different schema means a caller tried to bypass it.
        try:
            active_catalog = _remote_repository_catalog(source.remote_ontology)
        except OntologyApiError as exc:
            raise HTTPException(502, f"无法校验原子数据源: {exc}") from exc
        active_repo = next((item for item in active_catalog if item["id"] == source.remote_ontology.repository_id), None)
        if active_repo is None or source.doris_database != active_repo["dorisDatabase"]:
            raise HTTPException(400, "远程本体库必须与其 dorisDatabase 作为一个原子数据源切换")

    # Retrieval mode (semantic | graph). A local graph file is only accepted
    # for local/development sources; remote graph retrieval uses the active
    # remote repository API and has no local graph_path setting.
    if req.retrieval_mode is not None:
        mode = req.retrieval_mode.strip()
        if mode not in RETRIEVAL_MODES:
            raise HTTPException(400, f"未知检索模式: {req.retrieval_mode}")
        if mode != source.retrieval_mode:
            source.retrieval_mode = mode
            changed.append("retrieval_mode")

    if source.remote_ontology is not None or source.ontology_backend in {"production", "remote"}:
        if source.graph_path:
            source.graph_path = ""
            _mark("graph")
    elif req.graph:
        gp = _cwd_file(req.graph, label="图库文件")
        if not gp.is_file():
            raise HTTPException(400, f"图库文件不存在: {req.graph}")
        if str(gp) != source.graph_path:
            source.graph_path = str(gp)
            changed.append("graph")

    if _source_binding_signature(source) == binding_before:
        changed = [name for name in changed if name not in {"ontology", "database"}]

    if changed:
        # register_tool is idempotent — this rebinds the ontology/SQL tools to
        # the new store + db_path (or Doris connection).
        try:
            doris_conn = (
                _doris_http_conn(source.doris_api_url, source.doris_database, source.remote_ontology)
                if source.use_doris
                else None
            )
        except ValueError as e:
            raise HTTPException(400, str(e)) from e
        if register_global:
            register_all(
                source.ontology_store,
                source.db_path,
                doris=doris_conn,
                remote_ontology=source.remote_ontology,
            )
        # Reset sessions so the new system prompt / ontology take effect.
        if source is STATE:
            STATE.session = None
            STATE.report_session = None
            STATE.active_report_ids = []

    return JSONResponse({
        "changed": changed,
        "ontology": (
            f"{REMOTE_ONTOLOGY_PREFIX}{source.remote_ontology.repository_id}"
            if source.remote_ontology is not None
            else _cwd_relative_value(source.ontology_path)
        ),
        "database": (
            f"{REMOTE_DORIS_PREFIX}{source.remote_ontology.repository_id}"
            if source.use_doris and source.remote_ontology is not None
            else DORIS_SOURCE_VALUE
            if source.use_doris
            else _cwd_relative_value(source.db_path)
        ),
        # This write response is anonymous as well: echoing the real JDBC
        # string here would reopen the read surface §2.1 closes (an empty
        # ``PUT /api/sources`` would hand it straight back).  The frontend
        # consumes ``changed`` and the logical identifiers, never this field.
        "doris_jdbc_url": (
            _redacted_source_field(source.doris_jdbc_url) if source.use_doris else ""
        ),
        "doris_database": source.doris_database if source.use_doris else "",
        "namespace": source.ontology_namespace if source.remote_ontology else "",
        "retrieval_mode": source.retrieval_mode,
        "graph": (
            _cwd_relative_value(source.graph_path)
            if source.graph_path else ""
        ),
    })


@app.post("/api/graph/build")
def build_graph_endpoint(req: GraphBuildRequest) -> JSONResponse:
    """Build a NetworkX graph library from the given ontology xlsx and write it
    as `<stem>.graphml` in `dataset/graphs` (so it appears in the 图库源 list).
    Nodes = ontology elements; edges = 实体关系 (ER) + 本体元模型关系 (meta)."""
    cwd = Path(STATE.cwd)
    op = _cwd_file(req.ontology, label="本体文件")
    if not op.is_file():
        raise HTTPException(400, f"本体文件不存在: {req.ontology}")
    graph_dir = project_path(cwd, GRAPHS_DIR)
    graph_dir.mkdir(parents=True, exist_ok=True)
    out = graph_dir / (op.stem + ".graphml")
    try:
        from ..ontology.graph import build_from_xlsx
        stats = build_from_xlsx(str(op), str(out))
    except ImportError as e:
        raise HTTPException(500, f"未安装 networkx,无法构建图库: {e}")
    except Exception as e:
        raise HTTPException(400, f"图库构建失败: {e}")
    return JSONResponse({"graph": out.relative_to(cwd).as_posix(), "stats": stats})


@app.get("/api/system-prompt")
def get_system_prompt(mode: str = "data", session_id: str = "") -> JSONResponse:
    if mode == "report":
        session, _, _ = _report_context_state(session_id)
        if session is None:
            return JSONResponse({"system_prompt": "(尚未激活任何报表,选择一份报表后将显示对应的 system prompt。)"})
        return JSONResponse({"system_prompt": session.system_prompt})
    session = _ensure_session(session_id)
    return JSONResponse({"system_prompt": session.system_prompt})


@app.get("/api/ontology/seen")
def get_ontology_seen(mode: str = "data", session_id: str = "") -> JSONResponse:
    key = _session_key(session_id)
    session = _report_context_state(session_id)[0] if mode == "report" else (
        STATE.sessions.get(key) if key else STATE.session
    )
    if session is None:
        return JSONResponse({"entities": []})
    items = list(session.ontology_seen.values())
    items.sort(key=lambda r: (r["kind"], r["code"]))
    return JSONResponse({"entities": items})


@app.get("/api/ontology/all")
def get_ontology_all(session_id: str = "") -> JSONResponse:
    """Full ontology dump (for the "browse" side panel)."""
    source = _source_for_session(session_id)
    if source.remote_ontology is not None:
        result: dict[str, list[dict[str, str]]] = {
            "terms": [], "business_objects": [], "logical_entities": [],
            "attributes": [], "relations": [], "metrics": [], "dimensions": [],
            "activities": [], "processes": [], "rules": [], "meta_relations": [],
        }
        mappings = {
            "Term": ("terms", "term"),
            "BusinessObject": ("business_objects", "business_object"),
            "LogicalEntity": ("logical_entities", "logical_entity"),
            "BusinessAttribute": ("attributes", "attribute"),
            "Indicator": ("metrics", "metric"),
            "Dimension": ("dimensions", "dimension"),
            "Rule": ("rules", "rule"),
        }
        for type_name, (bucket, kind) in mappings.items():
            try:
                rows = source.remote_ontology.list_objects(type_name, 5000)
            except OntologyApiError as exc:
                raise HTTPException(502, f"远程本体浏览失败({type_name}): {exc}") from exc
            result[bucket] = [{
                "code": str(row.get("code") or row.get("identifierCode") or ""),
                "kind": kind,
                "name": str(row.get("label") or row.get("name") or row.get("code") or ""),
            } for row in rows]
        return JSONResponse(result)
    if source.ontology_store is None:
        raise HTTPException(500, "Ontology not loaded")
    s = source.ontology_store
    def _bundle(collection, kind):
        return [
            {"code": e.code, "kind": kind, "name": getattr(e, "name", e.code) or e.code}
            for e in collection.values()
        ]
    return JSONResponse({
        "terms": _bundle(s.terms, "term"),
        "business_objects": _bundle(s.business_objects, "business_object"),
        "logical_entities": _bundle(s.logical_entities, "logical_entity"),
        "attributes": _bundle(s.attributes, "attribute"),
        "relations": _bundle(s.relations, "relation"),
        "metrics": _bundle(s.metrics, "metric"),
        "dimensions": _bundle(s.dimensions, "dimension"),
        "activities": _bundle(s.activities, "activity"),
        "processes": _bundle(s.processes, "process"),
        "rules": _bundle(s.rules, "rule"),
        "meta_relations": _bundle(s.meta_relations, "meta_relation"),
    })


@app.post("/api/session/reset")
def reset_session(session_id: str = "") -> JSONResponse:
    key = _session_key(session_id)
    # Cancel/invalidate any running turn BEFORE detaching the session, so the
    # old request can never write into (or after) the reset state.
    _supersede_session("data", key)
    with STATE.registry_lock:
        if key:
            STATE.sessions.pop(key, None)
        else:
            STATE.session = None
    return JSONResponse({"ok": True})


# ---------------------------------------------------------------------------
# 角色选择(用户画像 + Agent 回答风格)
# ---------------------------------------------------------------------------
class RolesRequest(BaseModel):
    user_role: str = ""    # key in USER_ROLES, or "" to clear
    agent_pref: str = ""   # key in AGENT_PREFS, or "" to clear
    session_id: Optional[str] = None


@app.get("/api/roles")
def get_roles(session_id: str = "") -> JSONResponse:
    user_role, agent_pref = _role_values(session_id)
    return JSONResponse({
        "user_role": user_role,
        "agent_pref": agent_pref,
        "user_role_options": [{"key": k, "label": v[0], "desc": v[1]} for k, v in USER_ROLES.items()],
        "agent_pref_options": [{"key": k, "label": v[0], "desc": v[1]} for k, v in AGENT_PREFS.items()],
    }, headers={"Cache-Control": "no-store, no-cache, must-revalidate"})


@app.put("/api/roles")
def put_roles(req: RolesRequest) -> JSONResponse:
    # Validate against the known taxonomy; unknown keys clear the slot.
    user_role = req.user_role if req.user_role in USER_ROLES else ""
    agent_pref = req.agent_pref if req.agent_pref in AGENT_PREFS else ""
    key = _session_key(req.session_id)
    # Role changes mutate live session context, so they must not race a turn.
    data_lease = _guard_mutation("data", key)
    if data_lease is None:
        return _busy_response(str(req.session_id or ""))
    report_lease = _guard_mutation("report", key)
    if report_lease is None:
        _release_guard("data", key, data_lease)
        return _busy_response(str(req.session_id or ""))
    try:
        if key:
            STATE.roles_by_session[key] = (user_role, agent_pref)
        else:
            STATE.user_role = user_role
            STATE.agent_pref = agent_pref
        block = _role_block(req.session_id)
        # Apply to live sessions so the change takes effect on the next turn —
        # no conversation reset needed.
        data_session = STATE.sessions.get(key) if key else STATE.session
        report_session = STATE.report_sessions.get(key) if key else STATE.report_session
        if data_session is not None:
            data_session.set_role_block(block)
        if report_session is not None:
            report_session.set_role_block(block)
        return JSONResponse({"ok": True, "user_role": user_role, "agent_pref": agent_pref})
    finally:
        _release_guard("report", key, report_lease)
        _release_guard("data", key, data_lease)


# ---------------------------------------------------------------------------
# Conversation history (restorable 「最近」list)
# ---------------------------------------------------------------------------
class ConversationSaveRequest(BaseModel):
    mode: str = "data"                  # "data" | "report"
    title: Optional[str] = None
    chat_html: str = ""
    dashboard_html: str = ""
    ontology_html: str = ""
    tools_html: str = ""
    llm_html: str = ""
    sop_steps: list[dict[str, Any]] = Field(default_factory=list)
    # The active ontology/database context for this snapshot. Passwords are
    # deliberately excluded by the client and are never persisted.
    source_config: Optional[dict[str, Any]] = None
    cid: Optional[str] = None           # update in place when the browser has one
    first_user_question: str = ""       # visible first question captured by the browser
    session_id: Optional[str] = None
    # Structured AgentKit turns (text, tool runs, boards, evidence, hits) so a
    # reopened conversation can rebuild the AgentKit page, not just text.
    agentkit: Optional[dict[str, Any]] = None
    runtime_mode: Optional[Literal["data", "report"]] = None
    # Concurrency stamp: the turn_id / generation of the turn this snapshot
    # belongs to (emitted by the server in `done`).  When present, saves from
    # a superseded (reset/restore/activate) generation are rejected.
    turn_id: Optional[str] = None
    generation: Optional[int] = None


class ConversationRestoreRequest(BaseModel):
    id: str
    session_id: Optional[str] = None


def _require_conversation_store() -> ConversationStore:
    if STATE.conversation_store is None:
        raise HTTPException(500, "Server not configured; call configure() first.")
    return STATE.conversation_store


def _session_for_mode(mode: str, session_id: Optional[str] = None) -> Optional[WebSession]:
    if mode == "report":
        key = _session_key(session_id)
        return STATE.report_sessions.get(key) if key else STATE.report_session
    key = _session_key(session_id)
    return STATE.sessions.get(key) if key else STATE.session


def _conversation_sync(method: str, path: str, payload: Optional[dict[str, Any]] = None) -> Optional[dict[str, Any]]:
    """Best-effort backend-to-backend history sync; never blocks local use."""
    base = STATE.conversation_sync_url
    if not base:
        return None
    try:
        headers = {"Accept": "application/json", "Content-Type": "application/json"}
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8") if payload is not None else None
        req = Request(base + path, data=data, headers=headers, method=method.upper())
        # Sync is best-effort and must never hold the local UI for the old
        # five-second network timeout. The local store is authoritative for
        # interactive reads; writes/deletes can tolerate a short mirror wait.
        with urlopen(req, timeout=0.8) as response:
            return json.loads(response.read().decode("utf-8"))
    except (OSError, URLError, ValueError, json.JSONDecodeError):
        return None


def _history_ontology_entities(session: WebSession, messages: list[Any]) -> list[dict[str, Any]]:
    """Rebuild ontology hits from persisted tool results.

    Older conversation snapshots may have stale/missing ``ontology_html``.
    The tool result text is the durable source of truth, and it already
    contains the structured ``[CODE] label (Type)`` lines emitted by the
    remote ontology tools.  Reusing WebSession's source-aware parser keeps
    this migration identical to live analysis and avoids any LLM/API call.
    """
    tool_names: dict[str, str] = {}
    session.ontology_seen.clear()
    for message in messages or []:
        if not isinstance(message, dict):
            continue
        blocks = message.get("content")
        if not isinstance(blocks, list):
            continue
        role = message.get("role")
        if role == "assistant":
            for block in blocks:
                if isinstance(block, dict) and block.get("type") == "tool_use":
                    tool_id = str(block.get("id") or "")
                    name = str(block.get("name") or "")
                    if tool_id and name:
                        tool_names[tool_id] = name
            continue
        if role != "user":
            continue
        for block in blocks:
            if not isinstance(block, dict) or block.get("type") != "tool_result":
                continue
            content = block.get("content")
            if isinstance(content, list):
                content = "".join(
                    str(item.get("text") or "") for item in content
                    if isinstance(item, dict)
                )
            tool_name = tool_names.get(str(block.get("tool_use_id") or ""))
            session._extract_entities(str(content or ""), tool_name)
    return list(session.ontology_seen.values())


def _infer_history_source_config(messages: list[Any]) -> dict[str, str]:
    """Infer a Doris/repository source for snapshots created before source
    context was persisted.

    SQL tool results retain the schema used by the historical turn. This is a
    safe migration hint for old records; records without an identifiable
    ``ontology_*`` schema keep the currently selected source.
    """
    try:
        text = json.dumps(messages or [], ensure_ascii=False)
    except (TypeError, ValueError):
        return {}
    schemas = re.findall(
        r"\b(?:from|join|update|into)\s+([A-Za-z_][\w]*)\.",
        text,
        flags=re.IGNORECASE,
    )
    schemas = [schema for schema in schemas if schema.lower().startswith("ontology_")]
    if not schemas:
        return {}
    database = schemas[-1]
    lower = database.lower()
    repository_by_schema = (
        ("ontology_guangfeng", "__metaerp_repository__:4"),
        ("ontology_test", "__metaerp_repository__:2"),
        ("ontology_dev", "__metaerp_repository__:1"),
        ("ontology_demometaerp", "__metaerp_repository__:3"),
        ("ontology_demo", "__metaerp_repository__:3"),
    )
    source = {
        "database": DORIS_SOURCE_VALUE,
        "doris_database": database,
    }
    for prefix, repository in repository_by_schema:
        if lower.startswith(prefix):
            source["ontology"] = repository
            break
    return source


def _render_history_ontology_cards(entities: list[dict[str, Any]]) -> str:
    """Render migrated entity records using the same card contract as JS."""
    kind_labels = {
        "term": "术语", "business_object": "业务对象", "logical_entity": "逻辑实体",
        "attribute": "属性", "relation": "关系", "metric": "指标", "activity": "活动",
        "rule": "规则", "dimension": "维度", "process": "流程",
        "meta_relation": "元模型关系", "table_node": "表节点", "column": "列",
        "action": "动作", "event": "事件", "status": "状态", "dimension_derived_rule": "维度派生规则",
    }
    cards: list[str] = []
    for entity in entities:
        kind = str(entity.get("kind") or "ontology")
        code = str(entity.get("code") or "")
        key = str(entity.get("entity_key") or "")
        source = str(entity.get("source") or "")
        name = str(entity.get("name") or code)
        display = str(entity.get("display") or "")
        kind_label = kind_labels.get(kind, kind.upper())
        cards.append(
            f'<div class="entity-card {escape(kind)}" data-code="{escape(code)}" '
            f'data-entity-key="{escape(key)}" data-source="{escape(source)}" '
            f'data-kind="{escape(kind)}" data-repository-id="{escape(str(entity.get("repository_id") or ""))}" '
            f'data-name="{escape(name)}">'
            f'<div class="entity-head"><span class="entity-kind-tag">{escape(kind_label)}</span>'
            f'<span class="entity-code">{escape(code)}</span>'
            f'<span class="entity-name">{escape(name)}</span>'
            '<span class="entity-chevron">›</span></div>'
            f'<div class="entity-body">{escape(display)}</div></div>'
        )
    return "".join(cards)


def _load_conversation_record(store: ConversationStore, cid: str) -> Optional[dict[str, Any]]:
    """Load an active record from the local authoritative store."""
    record = store.get(cid)
    return record if record and not record.get("archived_at") else None


def _current_source_config(source: Any = None) -> dict[str, str]:
    """Return the non-secret source identity currently bound to the process."""
    source = source or STATE
    ontology = (
        f"__metaerp_repository__:{source.remote_ontology.repository_id}"
        if source.remote_ontology is not None
        else _cwd_relative_value(source.ontology_path)
    )
    database = DORIS_SOURCE_VALUE if source.use_doris else _cwd_relative_value(source.db_path)
    if source.use_doris and source.remote_ontology is not None:
        database = f"{REMOTE_DORIS_PREFIX}{source.remote_ontology.repository_id}"
    return sanitize_source_config({
        "ontology": ontology,
        "database": database,
        "retrieval_mode": source.retrieval_mode,
        "graph": _cwd_relative_value(source.graph_path),
        "doris_api_url": source.doris_api_url,
        "doris_jdbc_url": source.doris_jdbc_url,
        "doris_driver": source.doris_driver,
        "doris_username": source.doris_username,
        "doris_database": source.doris_database,
    })


def _history_source_matches_current(source_config: dict[str, str], source: Any = None) -> bool:
    if not source_config:
        return False
    current = _current_source_config(source)
    return all(str(current.get(key, "")) == str(value) for key, value in source_config.items())


def _resolved_history_source(rec: dict[str, Any]) -> dict[str, str]:
    source_config = sanitize_source_config(rec.get("source_config"))
    if source_config:
        return source_config
    return _infer_history_source_config(rec.get("messages") or [])


def _conversation_preview_payload(rec: dict[str, Any], requested_id: str) -> dict[str, Any]:
    metadata = ConversationStore._metadata(rec)
    preview = metadata.get("preview") if isinstance(metadata.get("preview"), list) else []
    # A few very old snapshots contain only rendered HTML. Keep that format as
    # a last-resort preview rather than making the legacy transcript invisible.
    legacy_preview_html = ""
    if not preview and rec.get("chat_html"):
        legacy_preview_html = str(rec.get("chat_html") or "")[:1_000_000]
    source_config = _resolved_history_source(rec)
    return {
        "id": rec.get("id") or requested_id,
        "title": metadata.get("title") or "未命名对话",
        "first_user_question": metadata.get("first_user_question") or "",
        "mode": metadata.get("mode") or "data",
        "preview": preview,
        "chat_html_preview": legacy_preview_html,
        "turn_count": metadata.get("turn_count", 0),
        "source_config_needs_restore": bool(source_config),
        "has_ontology_html": bool(rec.get("ontology_html")),
    }


def _activate_conversation_record(
    store: ConversationStore,
    rec: dict[str, Any],
    requested_id: str,
    session_id: Optional[str] = None,
    *,
    unified: bool = False,
) -> dict[str, Any]:
    """Restore only server-side context; HTML is deliberately not touched here."""
    mode = rec.get("mode") if rec.get("mode") in ("data", "report") else "data"
    # A restore replaces the session context: cancel any running turn first so
    # the old request can never commit into (or after) the restored state.
    runtime_mode = (rec.get("agentkit") or {}).get("runtimeMode") if unified else None
    if runtime_mode not in ("data", "report"):
        runtime_mode = mode
    _supersede_session(runtime_mode, _session_key(session_id))
    messages = rec.get("messages") if isinstance(rec.get("messages"), list) else []
    source_restore_error = ""
    source_config = _resolved_history_source(rec)

    # Source switching is expensive (ontology load + tool registration). It is
    # skipped when the historical source is already the active source.
    source = _source_for_session(session_id)
    if source_config and not _history_source_matches_current(source_config, source):
        allowed_source_fields = {
            "ontology", "database", "retrieval_mode", "graph",
            "doris_api_url", "doris_jdbc_url", "doris_driver",
            "doris_username", "doris_database",
        }
        try:
            put_sources_endpoint(SourcesUpdate(session_id=session_id, **{
                key: value
                for key, value in source_config.items()
                if key in allowed_source_fields and value not in (None, "")
            }))
        except HTTPException as exc:
            source_restore_error = str(exc.detail or exc)
        except Exception as exc:  # malformed/removed old sources are non-fatal
            source_restore_error = str(exc)

    context_restored = False
    report_restore_error = ""
    unavailable_report_context = None
    if runtime_mode == "report":
        report_context = (rec.get("agentkit") or {}).get("reportContext") or {}
        report_ids = report_context.get("reportIds") or []
        try:
            if report_ids:
                report_activate(ReportActivate(
                    session_id=session_id, report_ids=report_ids,
                    with_db=report_context.get("withDb", True),
                ))
            elif report_context.get("generated"):
                report_generate(session_id or "")
                if report_context.get("withDb") is False:
                    report_config(ReportConfigUpdate(session_id=session_id, with_db=False))
        except Exception as exc:
            report_restore_error = str(getattr(exc, "detail", None) or exc)
            _set_report_context(session_id, None, [], True)
        session = _session_for_mode("report", session_id)
        if unified and session is None:
            if not report_restore_error:
                report_restore_error = "旧会话没有可恢复的报表附件，可重新添加原文件。"
            unavailable_report_context = report_context or None
            runtime_mode = "data"
    if runtime_mode == "data":
        if _session_key(session_id) or STATE.session is None:
            session = _ensure_session(session_id)
        else:
            session = STATE.session
    if session is not None:
        _restore_session_transcript(session, messages, rec.get("first_user_question"), rec.get("analysis_context"))
        session.unavailable_report_context = unavailable_report_context
        context_restored = True

    # Lightweight Recovery is restored only into real WebSessions (legacy
    # SimpleNamespace fakes never carry the state machine).  A missing or
    # legacy snapshot normalizes to PLANNED; a persisted RUNNING snapshot
    # downgrades to FAILED_RETRYABLE / INTERRUPTED_DURING_EXECUTION.  Real
    # WebSessions restore through the domain entry, which rebuilds the retry
    # descriptor from THIS session's persisted assistant tool_use messages
    # (never from snapshot SQL or browser input); a resumable WAITING_USER
    # snapshot also reinstates the pending AskUser handle so
    # continue_with_choice can resume the same recovery turn.
    restored = None
    recovery_state = rec.get("recovery_state") if runtime_mode == "report" or not report_restore_error else None
    if hasattr(session, "restore_recovery_state"):
        restored = session.restore_recovery_state(recovery_state)
    elif hasattr(session, "recovery") and getattr(session, "recovery", None) is not None:
        session.recovery = RecoveryState(recovery_state)
        restored = session.recovery_state
    if restored and restored.get("status") == WAITING_USER:
        pending = restored.get("pending_user") or {}
        tool_use_id = pending.get("tool_use_id")
        if tool_use_id:
            session.pending_tool_use_id = tool_use_id
            session.pending_choice_spec = {
                "question": pending.get("question", ""),
                "options": pending.get("options", []),
            }

    # New snapshots already contain rendered ontology HTML. Only old records
    # need the compatibility scan/migration, which can be noticeably costly.
    active_session = _session_for_mode(runtime_mode, session_id)
    if active_session is not None and not str(rec.get("ontology_html") or "").strip():
        migrated_entities = _history_ontology_entities(active_session, messages)
        if migrated_entities:
            migrated_html = _render_history_ontology_cards(migrated_entities)
            if migrated_html != (rec.get("ontology_html") or ""):
                rec["ontology_html"] = migrated_html
                store.update_ontology_html(str(rec.get("id") or requested_id), migrated_html)

    return {
        "id": rec.get("id") or requested_id,
        "mode": mode,
        "runtime_mode": runtime_mode,
        "title": ConversationStore._metadata(rec).get("title") or "未命名对话",
        "first_user_question": ConversationStore._metadata(rec).get("first_user_question") or "",
        "source_config": source_config,
        "source_restore_error": source_restore_error,
        "report_restore_error": report_restore_error,
        "awaiting_choice": bool(restored and restored.get("status") == WAITING_USER and getattr(session, "pending_tool_use_id", None)),
        "context_restored": context_restored,
    }


def _session_analysis_context(session: Optional[WebSession]) -> Optional[dict[str, Any]]:
    context = getattr(session, "analysis_context", None)
    return context.to_dict() if context is not None else None


def _restore_session_transcript(session: WebSession, messages: list, first_question: Any, analysis_context: Any = None) -> None:
    session.messages = list(messages)
    session.first_user_question = str(first_question or "")
    session.pending_tool_use_id = None
    session.pending_choice_spec = None
    session._pending_sibling_results = []
    if hasattr(session, "restore_analysis_context"):
        session.restore_analysis_context(analysis_context)


@app.get("/api/conversations/mirror")
def conversations_mirror_status() -> JSONResponse:
    """Read-only view of the PostgreSQL conversation mirror.

    `rows` is what the table actually holds, so a deployment can be verified
    without shell access or log files.
    """
    from . import conversation_pg

    payload = conversation_pg.status()
    payload["rows"] = conversation_pg.count()
    return JSONResponse(payload)


@app.get("/api/conversations")
def list_conversations(mode: Optional[str] = None) -> JSONResponse:
    store = _require_conversation_store()
    # Do not wait for CONVERSATION_SYNC_URL here. The local metadata index is
    # intentionally the fast path; remote mirroring is handled on writes and
    # a remote outage must not hide locally available history.
    return JSONResponse({"conversations": store.list(mode)})


@app.exception_handler(ArchivedConversationError)
async def archived_conversation_error(_request: Request, _error: ArchivedConversationError) -> JSONResponse:
    return JSONResponse({"detail": "会话已归档，请新建会话后继续分析"}, status_code=409)


@app.exception_handler(ArchiveMirrorUnavailable)
async def archive_mirror_unavailable(_request: Request, _error: ArchiveMirrorUnavailable) -> JSONResponse:
    return JSONResponse({"detail": "会话数据库暂不可用，请稍后重试归档"}, status_code=503)


@app.exception_handler(ReportStorageUnavailable)
async def report_storage_unavailable(_request: Request, error: ReportStorageUnavailable) -> JSONResponse:
    return JSONResponse({"detail": str(error)}, status_code=503)


@app.post("/api/conversations/{cid}/archive")
def archive_conversation(cid: str) -> JSONResponse:
    if not _require_conversation_store().archive(cid):
        raise HTTPException(404, "未找到该会话")
    return JSONResponse({"ok": True, "id": cid})


@app.post("/api/conversations/save")
def save_conversation(req: ConversationSaveRequest) -> JSONResponse:
    """Snapshot the active session of `mode` (its messages) + the supplied
    client-rendered chat/dashboard HTML, so it can be relisted and restored."""
    store = _require_conversation_store()
    mode = req.mode if req.mode in ("data", "report") else "data"
    runtime_mode = (req.runtime_mode or mode) if req.agentkit else mode
    key = _session_key(req.session_id)
    # A stale turn (one that finished before a reset/restore/activate) must
    # never overwrite the newer session snapshot.
    if req.generation is not None:
        slot = STATE.session_slots.get(_slot_key(runtime_mode, key))
        if slot is not None and slot.generation != req.generation:
            return _superseded_response(str(req.session_id or ""))
    session = _session_for_mode(runtime_mode, req.session_id)
    safe_source_config = sanitize_source_config(req.source_config)
    if req.agentkit and not req.cid and key and session is not None:
        binding = _current_source_config(_source_for_session(key))
        safe_source_config = {
            field: binding[field]
            for field in ("ontology", "database", "retrieval_mode", "graph", "doris_database")
            if field in binding
        }
    messages = list(session.messages) if session else []
    agentkit = req.agentkit
    if agentkit:
        agentkit = {name: agentkit[name] for name in ("version", "turns", "handoff", "pendingChoice") if name in agentkit}
        if req.runtime_mode:
            agentkit["runtimeMode"] = runtime_mode
        if runtime_mode == "report" and session is not None:
            _, report_ids, with_db = _report_context_state(req.session_id)
            agentkit["reportContext"] = {"reportIds": report_ids, "withDb": with_db, "generated": not report_ids}
        elif unavailable := getattr(session, "unavailable_report_context", None):
            # A plain follow-up after a failed restore must retain the old IDs.
            agentkit.update(runtimeMode="report", reportContext=unavailable)
        try:
            bounded_agentkit(agentkit)
        except (ValueError, TypeError) as exc:
            raise HTTPException(422, str(exc)) from exc
    summary = store.save(
        mode=mode,
        title=req.title or "未命名对话",
        messages=messages,
        chat_html=req.chat_html,
        dashboard_html=req.dashboard_html,
        ontology_html=req.ontology_html,
        tools_html=req.tools_html,
        llm_html=req.llm_html,
        sop_steps=req.sop_steps,
        # An empty client snapshot means metadata was unavailable; on an
        # update it must not erase the source already captured for the record.
        source_config=safe_source_config or None,
        cid=req.cid,
        first_user_question_override=(
            req.first_user_question.strip()
            or (session.first_user_question if session else "")
        ),
        # The browser is never authoritative for Recovery: the server-side
        # session snapshot is read here and normalized at the persistence
        # boundary.  Sessions without the state machine (legacy/test fakes)
        # simply omit the field.
        recovery_state=(
            session.recovery_state
            if session is not None and hasattr(session, "recovery_state")
            else None
        ),
        analysis_context=_session_analysis_context(session),
        agentkit=agentkit,
        # An AgentKit save owns the structured turns only; keep the legacy
        # HTML/SOP/messages snapshots the Pro UI stored for this conversation.
        preserve_legacy=bool(req.agentkit),
    )
    # Local storage is authoritative. A configured sync URL is intentionally
    # not consulted here: an old mirror must never overwrite the canonical
    # title, id, timestamp, or mode returned to the browser.
    return JSONResponse(summary)


@app.post("/api/conversations/restore")
def restore_conversation(req: ConversationRestoreRequest) -> JSONResponse:
    """Legacy all-at-once restore endpoint kept for older clients."""
    store = _require_conversation_store()
    rec = _load_conversation_record(store, req.id)
    if not rec:
        raise HTTPException(404, f"conversation not found: {req.id}")
    activated = _activate_conversation_record(store, rec, req.id, req.session_id)
    return JSONResponse({
        **activated,
        "chat_html": rec.get("chat_html") or "",
        "dashboard_html": rec.get("dashboard_html") or "",
        "ontology_html": rec.get("ontology_html") or "",
        "tools_html": rec.get("tools_html") or "",
        "llm_html": rec.get("llm_html") or "",
        "sop_steps": rec.get("sop_steps") or [],
    })


@app.get("/api/conversations/{cid}/preview")
def preview_conversation(cid: str) -> JSONResponse:
    """Return only metadata and a bounded text transcript for fast rendering."""
    store = _require_conversation_store()
    rec = _load_conversation_record(store, cid)
    if not rec:
        raise HTTPException(404, f"conversation not found: {cid}")
    return JSONResponse(_conversation_preview_payload(rec, cid))


@app.get("/api/conversations/{cid}/assets")
def conversation_assets(cid: str) -> JSONResponse:
    """Return renderable assets without restoring process-global context."""
    store = _require_conversation_store()
    rec = _load_conversation_record(store, cid)
    if not rec:
        raise HTTPException(404, f"conversation not found: {cid}")
    return JSONResponse({
        "id": rec.get("id") or cid,
        "mode": rec.get("mode") or "data",
        # chat_html is included for visual fidelity with existing snapshots;
        # it is loaded after the lightweight preview and never sent by list().
        "chat_html": rec.get("chat_html") or "",
        "dashboard_html": rec.get("dashboard_html") or "",
        "ontology_html": rec.get("ontology_html") or "",
        "tools_html": rec.get("tools_html") or "",
        "llm_html": rec.get("llm_html") or "",
        "sop_steps": rec.get("sop_steps") or [],
    })


@app.post("/api/conversations/{cid}/activate")
def activate_conversation(cid: str, session_id: str = "", unified: bool = False) -> JSONResponse:
    """Restore messages/source/session after the preview is visible.

    A supplied session_id is materialised first so the restore lands in the
    caller's session; the effective key is echoed back so the client keeps
    asking follow-up questions in the analysis context it just restored.
    """
    store = _require_conversation_store()
    rec = _load_conversation_record(store, cid)
    if not rec:
        raise HTTPException(404, f"conversation not found: {cid}")
    key = _session_key(session_id)
    if key:
        _ensure_session(key)
    payload = _activate_conversation_record(store, rec, cid, key or None, unified=unified)
    payload["session_id"] = str(session_id or "").strip()[:128]
    # One round trip restores both the text history and the AgentKit snapshot
    # (boards/evidence/hits), so the client needs no second record fetch.
    payload["messages"] = [
        message for message in rec.get("messages") or [] if not is_internal_user_message(message)
    ]
    payload["agentkit"] = rec.get("agentkit") or {}
    if unified and payload["runtime_mode"] == "report":
        payload["report_context"] = _report_status_payload(key)
    return JSONResponse(payload)


@app.get("/api/conversations/{cid}/record")
def get_conversation_record(cid: str) -> JSONResponse:
    """Internal read endpoint used by a development client syncing history."""
    store = _require_conversation_store()
    rec = _load_conversation_record(store, cid)
    if not rec:
        raise HTTPException(404, f"conversation not found: {cid}")
    return JSONResponse({"conversation": rec})


@app.get("/api/conversations/trash")
def list_conversation_trash() -> JSONResponse:
    """List deleted conversations: metadata only, never the transcript."""
    store = _require_conversation_store()
    return JSONResponse(store.trash_listing())


@app.post("/api/conversations/trash/{cid}/restore")
def restore_conversation_from_trash(cid: str) -> JSONResponse:
    """Move one trashed conversation back to the active history surface."""
    store = _require_conversation_store()
    try:
        result = store.restore(cid)
    except ValueError:
        raise HTTPException(400, f"invalid conversation id: {cid}")
    if not result.get("ok"):
        raise HTTPException(404, f"conversation not in trash: {cid}")
    payload = {"ok": True, "id": result.get("id") or cid}
    if result.get("already_active"):
        payload["already_active"] = True
    return JSONResponse(payload)


def _handoff_scope_text(scope: Optional[dict[str, Any]]) -> str:
    """Render a V6.1 handoff scope into the prompt prefix.

    The anchor and period are mandatory: a card without them cannot be matched
    to an ontology code, so the turn is rejected instead of silently answering
    a different question.  Returns "" when no scope was handed over.
    """
    if not scope:
        return ""
    if not isinstance(scope, dict):
        raise HTTPException(400, "交接范围格式无效")
    anchor = str(scope.get("anchor") or "").strip()
    period = str(scope.get("period") or "").strip()
    if not anchor:
        raise HTTPException(400, "交接范围缺少风险或指标锚点，无法对齐口径")
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,63}", anchor):
        raise HTTPException(400, "交接范围的锚点编码无效")
    if not period:
        raise HTTPException(400, "交接范围缺少统计期间")
    if not re.fullmatch(r"[0-9]{4}[A-Za-z0-9_.~:+-]{0,31}", period):
        raise HTTPException(400, "交接范围的统计期间格式无效")
    raw_filters = scope.get("filters")
    if raw_filters is not None and not isinstance(raw_filters, dict):
        raise HTTPException(400, "交接范围的筛选条件格式无效")
    filters = raw_filters if isinstance(raw_filters, dict) else {}
    if len(filters) > 20:
        raise HTTPException(400, "交接范围的筛选条件过多")
    raw_evidence = scope.get("evidence")
    if raw_evidence is not None and (
        not isinstance(raw_evidence, list)
        or any(not isinstance(item, str) or not item.strip() for item in raw_evidence)
    ):
        raise HTTPException(400, "交接范围的证据引用格式无效")
    evidence = [str(item) for item in (raw_evidence or [])]
    if len(evidence) > 20:
        raise HTTPException(400, "交接范围的证据引用过多")
    filter_text = "；".join(f"{key}={value}" for key, value in filters.items())
    parts = [
        "[来源卡带入的分析范围]",
        f"来源={scope.get('source') or '未标注'}",
        f"锚点={anchor}",
        f"期间={period}",
    ]
    if filter_text:
        parts.append(f"筛选={filter_text}")
    if evidence:
        parts.append(f"证据引用={', '.join(evidence)}")
    if scope.get("handoff_id") or scope.get("handoffId"):
        parts.append(f"交接号={scope.get('handoff_id') or scope.get('handoffId')}")
    parts.append("请先按该范围核对期间、筛选与指标口径；范围与问题冲突或数据不足时先澄清。")
    return "；".join(parts)


def _scope_ack_event(scope: Optional[dict[str, Any]]) -> Optional[dict[str, Any]]:
    """First stream frame: the range the turn actually accepted.

    The page echoes this to the user so a handed-over card range is confirmed
    by the analysis service, not just by the browser.
    """
    if not scope:
        return None
    return {
        "type": "scope_accepted",
        "scope": {
            "source": str(scope.get("source") or ""),
            "anchor": str(scope.get("anchor") or ""),
            "period": str(scope.get("period") or ""),
            "filters": dict(scope.get("filters") or {}),
            "evidence": [str(item) for item in (scope.get("evidence") or [])],
            "handoff_id": str(scope.get("handoff_id") or scope.get("handoffId") or ""),
        },
    }


def _with_scope_ack(scope: Optional[dict[str, Any]], events):
    ack = _scope_ack_event(scope)
    if ack is not None:
        yield ack
    yield from events


@app.post("/api/analysis360/handoff")
def analysis360_handoff(req: Analysis360HandoffRequest) -> JSONResponse:
    """Store a card clause for 深度分析; the analysis page opens with the id."""
    from ..analysis360 import handoff as a360_handoff
    try:
        handoff_id, context = a360_handoff.STORE.put(req.model_dump(), owner_key=verified_owner().key())
    except a360_handoff.HandoffRejected as exc:
        raise HTTPException(400, str(exc)) from exc
    return JSONResponse({"id": handoff_id, "prompt": a360_handoff.visible_text(context)})


@app.get("/api/analysis360/handoff/{handoff_id}")
def analysis360_handoff_get(handoff_id: str) -> JSONResponse:
    from ..analysis360 import handoff as a360_handoff
    context = a360_handoff.STORE.get(handoff_id, owner_key=verified_owner().key())
    if context is None:
        raise HTTPException(404, "深度分析交接已失效，请回到卡片重新点击“深度分析”")
    return JSONResponse({"id": handoff_id, "kind": context["kind"],
                         "prompt": a360_handoff.visible_text(context),
                         "clause": context["clause"], "card": context["card"], "period": context["period"]},
                        headers=_NO_STORE_HEADERS)


def _chat_response(req: ChatRequest):
    message = (req.message or "").strip()
    if not message:
        raise HTTPException(400, "empty message")
    scope_text = _handoff_scope_text(req.scope)
    prompt = f"{scope_text}\n\n用户问: {message}" if scope_text else message
    if req.analysis360_handoff:
        from ..analysis360 import handoff as a360_handoff
        context = a360_handoff.STORE.get(req.analysis360_handoff, owner_key=verified_owner().key())
        if context is None:
            raise HTTPException(400, "深度分析交接已失效，请回到卡片重新点击“深度分析”")
        session = _ensure_analysis360_session(req.session_id, context)
        try:
            slot, lease, turn_id, ticket, cancel = _begin_turn("data", req.session_id)
        except HTTPException as exc:
            return _turn_guard_json_response(exc)
        def open_handoff():
            session.registered_source.allow_queries = False
            try:
                yield from session.generate_turn(a360_handoff.opening_message(context), a360_handoff.visible_text(context))
            finally:
                session.registered_source.allow_queries = True

        return _run_turn_stream(session, open_handoff(), slot, lease, turn_id, ticket, cancel)
    session = _ensure_session(req.session_id)
    try:
        slot, lease, turn_id, ticket, cancel = _begin_turn("data", req.session_id)
    except HTTPException as exc:
        return _turn_guard_json_response(exc)
    return _run_turn_stream(
        session,
        _with_scope_ack(req.scope, session.generate_turn(prompt, req.visible_user_text)),
        slot, lease, turn_id, ticket, cancel,
    )


@app.post("/api/chat")
def chat(req: ChatRequest):
    return _chat_response(req)


ANALYSIS360_HISTORY_DIR = Path("dataset/analysis360-history")
def _cockpit_history_target(session_id: Optional[str] = None):
    owner = verified_owner()
    if session_id is not None:
        cockpit_session_id(session_id)
    previous = previous_owner(owner)
    store = cockpit_store()
    legacy_root = project_path(STATE.cwd or os.getcwd(), ANALYSIS360_HISTORY_DIR)
    for target in (owner, previous):
        if target is None:
            continue
        for old_id in legacy_ids(target):
            if session_id is None or old_id == session_id:
                store.import_legacy(target, old_id, legacy_root)
    if session_id and previous and store.get(owner, session_id) is None and store.get(previous, session_id):
        # Continue the explicitly assigned PG row in place. New IDs always use the account.
        return previous, store, None
    return owner, store, previous


def _cockpit_text_messages(messages: list[dict]) -> list[dict]:
    transcript = []
    for message in messages:
        if is_internal_user_message(message) or message.get("role") not in ("user", "assistant"):
            continue
        content = message.get("content")
        if isinstance(content, list):
            content = "\n".join(str(block.get("text") or "") for block in content
                                if isinstance(block, dict) and block.get("type") == "text")
        if isinstance(content, str) and content:
            transcript.append({"role": message["role"], "content": content})
    return transcript


def _cockpit_legacy_messages(turns: list[dict]) -> list[dict]:
    messages = []
    for turn in turns:
        if not isinstance(turn, dict):
            continue
        assistant = turn.get("assistant")
        for role, text in (("user", turn.get("user")),
                           ("assistant", assistant.get("text") if isinstance(assistant, dict) else None)):
            if isinstance(text, str) and text:
                messages.append({"role": role, "content": text})
    return messages


class Analysis360HistoryRequest(BaseModel):
    session_id: str
    revision: int = Field(ge=1)
    turns: List[dict] = Field(default_factory=list)


@app.get("/api/analysis360/history")
def list_analysis360_history() -> JSONResponse:
    owner, store, previous = _cockpit_history_target()
    return JSONResponse({"conversations": store.list(owner, previous)}, headers=_NO_STORE_HEADERS)


@app.get("/api/analysis360/history/{session_id}")
def get_analysis360_history(session_id: str) -> JSONResponse:
    owner, store, _ = _cockpit_history_target(session_id)
    record = store.get(owner, session_id)
    if not record or record["archived_at"]:
        raise HTTPException(404, "未找到该 360 会话")
    runtime = record["runtime"]
    return JSONResponse({
        **{key: record[key] for key in ("id", "title", "updated", "turns", "revision")},
        "messages": _cockpit_text_messages(runtime.get("messages", [])),
        "pending_choice": runtime.get("pending_choice"),
    }, headers=_NO_STORE_HEADERS)


@app.post("/api/analysis360/history/{session_id}/archive")
def archive_analysis360_history(session_id: str) -> JSONResponse:
    owner, store, _ = _cockpit_history_target(session_id)
    store.archive(owner, session_id)
    return JSONResponse({"ok": True, "id": session_id})


@app.post("/api/analysis360/history")
def save_analysis360_history(req: Analysis360HistoryRequest) -> JSONResponse:
    owner, store, _ = _cockpit_history_target(req.session_id)
    try:
        snapshot = bounded_agentkit({"turns": req.turns})
    except ValueError as error:
        raise HTTPException(422, str(error)) from error
    store.save_turns(owner, req.session_id, req.revision, snapshot.get("turns", []))
    return JSONResponse({"ok": True, "id": req.session_id})


def _restore_cockpit_runtime(session, record) -> None:
    if record is None:
        return
    runtime = record["runtime"]
    messages = runtime.get("messages") or _cockpit_legacy_messages(record["turns"])
    _restore_session_transcript(session, messages, runtime.get("first_question") or record["title"],
                                runtime.get("analysis_context"))
    session.registered_source.restore(runtime.get("run") or {})
    session.restore_recovery_state(runtime.get("recovery"))
    pending = runtime.get("pending_choice")
    if pending:
        session.pending_tool_use_id = pending["tool_use_id"]
        session.pending_choice_spec = {"question": pending["question"], "options": pending["options"]}
        session._pending_sibling_results = runtime.get("pending_siblings", [])


def _cockpit_turn_stream(session_id: str, generate, *, direct: bool = False, handoff=None):
    owner, store, _ = _cockpit_history_target(session_id)
    record = store.get(owner, session_id)
    if record and record["archived_at"]:
        raise HTTPException(404, "未找到该 360 会话")
    if record is None and not (direct or handoff):
        raise HTTPException(403, "请在 Cockpit 中打开或新建会话")
    principal = verified_owner()
    key = principal.key(session_id)
    saved_handoff = record["runtime"].get("handoff") if record else handoff
    session = _build_cockpit_analysis_session(key, saved_handoff)
    session.registered_source.allow_queries = handoff is None
    try:
        slot, lease, turn_id, ticket, cancel = _begin_turn("cockpit", key, principal_session_id=principal.key())
    except HTTPException as error:
        return _turn_guard_json_response(error)

    def events():
        try:
            with store.locked(owner, session_id) as connection:
                latest = store.get(owner, session_id, connection)
                if latest and latest["archived_at"]:
                    raise HTTPException(404, "未找到该 360 会话")
                _restore_cockpit_runtime(session, latest)
                if latest is not None:
                    session.registered_source.handoff = latest["runtime"].get("handoff")
                for event in generate(session):
                    kind = event.get("type")
                    if kind in {"done", "user_choice_requested"} and not cancel.is_set():
                        pending = None
                        if kind == "user_choice_requested":
                            pending = {field: event[field] for field in ("tool_use_id", "question", "options")}
                        runtime = {
                            "messages": session.messages,
                            "first_question": session.first_user_question,
                            "analysis_context": _session_analysis_context(session),
                            "recovery": session.recovery_state,
                            "run": session.registered_source.snapshot(),
                            "handoff": session.registered_source.handoff,
                            "pending_choice": pending,
                            "pending_siblings": session._pending_sibling_results if pending else [],
                        }
                        title = session.first_user_question or "360 分析"
                        revision = store.checkpoint(connection, owner, session_id, title, runtime)
                        event = {**event, "cockpit_revision": revision}
                    yield event
        except HTTPException as error:
            yield {"type": "error", "message": str(error.detail), "code": error.status_code}

    return _run_turn_stream(session, events(), slot, lease, turn_id, ticket, cancel)


@app.post("/api/analysis360/chat")
def analysis360_chat(req: ChatRequest):
    session_id = cockpit_session_id(req.session_id)
    message = (req.message or "").strip()
    if not message:
        raise HTTPException(400, "empty message")
    if req.analysis360_handoff:
        from ..analysis360 import handoff as a360_handoff
        handoff = a360_handoff.STORE.get(req.analysis360_handoff, owner_key=verified_owner().key())
        if handoff is None:
            raise HTTPException(400, "深度分析交接已失效，请回到卡片重新点击“深度分析”")
        return _cockpit_turn_stream(session_id, lambda session: session.generate_turn(
            a360_handoff.opening_message(handoff), a360_handoff.visible_text(handoff)), handoff=handoff)
    scope_text = _handoff_scope_text(req.scope)
    prompt = f"{scope_text}\n\n用户问: {message}" if scope_text else message
    return _cockpit_turn_stream(session_id, lambda session: _with_scope_ack(
        req.scope, session.generate_turn(prompt, req.visible_user_text)), direct=req.analysis360_direct)


@app.post("/api/choice")
def choice(req: ChoiceRequest):
    """Resume a turn that paused on an AskUser tool call."""
    key = _session_key(req.session_id)
    session = STATE.sessions.get(key) if key else STATE.session
    if not session:
        raise HTTPException(400, "No active session")
    if not session.pending_tool_use_id:
        raise HTTPException(400, "No pending user choice")
    ids, labels = req.normalized()
    try:
        slot, lease, turn_id, ticket, cancel = _begin_turn("data", req.session_id)
    except HTTPException as exc:
        return _turn_guard_json_response(exc)
    return _run_turn_stream(
        session,
        session.continue_with_choice(ids, labels),
        slot, lease, turn_id, ticket, cancel,
    )


@app.post("/api/analysis360/choice")
def analysis360_choice(req: ChoiceRequest):
    session_id = cockpit_session_id(req.session_id)
    ids, labels = req.normalized()

    def continue_choice(session):
        if not session.pending_tool_use_id:
            raise HTTPException(409, "没有待处理的澄清问题")
        return session.continue_with_choice(ids, labels)

    return _cockpit_turn_stream(session_id, continue_choice)


@app.post("/api/analysis360/ontology/subgraph")
def cockpit_ontology_subgraph(req: OntologySubgraphRequest):
    from ..analysis360.ontology import REPOSITORY_ID, load_config, visual_subgraph

    verified_owner()
    cockpit_session_id(req.session_id)
    if req.repository_id and req.repository_id != REPOSITORY_ID:
        raise HTTPException(409, "本体实体与当前 Cockpit 本体库不一致")
    try:
        return JSONResponse(visual_subgraph(load_config(), req.code, req.strategy))
    except ValueError as exc:
        raise HTTPException(404, str(exc)) from exc


@app.post("/api/experimental/langgraph/chat")
def experimental_langgraph_chat(req: ChatRequest):
    """Opt-in LangGraph turn loop; the legacy data session is untouched."""
    _require_langgraph_experiment()
    message = (req.message or "").strip()
    if not message:
        raise HTTPException(400, "empty message")
    session = _ensure_experimental_session(req.session_id)
    try:
        slot, lease, turn_id, ticket, cancel = _begin_turn(
            EXPERIMENTAL_LANGGRAPH_MODE, req.session_id,
        )
    except HTTPException as exc:
        return _turn_guard_json_response(exc)
    response = _run_turn_stream(
        session,
        session.generate_turn(message, req.visible_user_text),
        slot, lease, turn_id, ticket, cancel,
    )
    response.headers["X-Agent-Engine"] = "langgraph-experimental"
    return response


@app.post("/api/experimental/langgraph/choice")
def experimental_langgraph_choice(req: ChoiceRequest):
    """Resume an AskUser pause owned by the experimental registry."""
    _require_langgraph_experiment()
    session = _experimental_session_for_choice(req.session_id)
    if session is None:
        raise HTTPException(400, "No active experimental session")
    if not session.pending_tool_use_id:
        raise HTTPException(400, "No pending user choice")
    ids, labels = req.normalized()
    try:
        slot, lease, turn_id, ticket, cancel = _begin_turn(
            EXPERIMENTAL_LANGGRAPH_MODE, req.session_id,
        )
    except HTTPException as exc:
        return _turn_guard_json_response(exc)
    response = _run_turn_stream(
        session,
        session.continue_with_choice(ids, labels),
        slot, lease, turn_id, ticket, cancel,
    )
    response.headers["X-Agent-Engine"] = "langgraph-experimental"
    return response


# ---------------------------------------------------------------------------
# Task alert (行动 → 转督办) proxy to the external task-order service
# ---------------------------------------------------------------------------

TASK_ALERT_LEVELS = {"ALERT", "WARNING"}

# 临时关键词 → bpDefinitionId 映射：按行动内容选择流程定义 ID。
# 与上游确认后可替换为正式配置；关键词按优先级排序，先命中先得。
TASK_ALERT_BP_KEYWORDS = (
    ("销售项目", "2081949636117516289"),
    ("投标", "2081949636117516289"),
    ("开票", "2081949636205596674"),
    ("回款", "2081949636213985282"),
    ("关闭", "2090377006986399746"),
    ("履约单", "2081949636163653634"),
    ("线索", "2082310961683353602"),
    ("项目", "2082310961716908034"),
    ("合同", "2082310961754656769"),
    ("订单", "2081949636146876418"),
    ("生产", "2081949636172042241"),
    ("发货", "2081949636180430849"),
    ("签收", "2081949636188819457"),
    ("验收", "2081949636197208066"),
)


def _match_task_alert_bp_definition(text: str) -> Optional[int]:
    """Pick a bpDefinitionId from the action text by keyword (temporary)."""
    for keyword, bp_id in TASK_ALERT_BP_KEYWORDS:
        if keyword in text:
            return int(bp_id)
    return None


# ---------------------------------------------------------------------------
# X360 流程定义解析（只读）
#
# Spec: docs/specs/x360-process-definition-integration.md §5.8（唯一真值表）。
# bpDefinitionId 只有三个合法来源：入参 / X360 / 遗留关键词表；任何分支都不许"造"ID。
# ---------------------------------------------------------------------------

#: 解析结果的来源，如实写进响应与日志（不得把回退写成成功解析）。
TASK_ALERT_SOURCE_REQUEST = "request"
TASK_ALERT_SOURCE_X360 = "x360"
TASK_ALERT_SOURCE_STATIC = "static_fallback"
TASK_ALERT_SOURCE_DEFAULT = "default"

#: ``X360_BP_ID_LEVEL``：按 API 文档默认取流程定义 ID；``activity`` 一键回退。
TASK_ALERT_BP_ID_LEVEL_ENV = "X360_BP_ID_LEVEL"
TASK_ALERT_BP_ID_LEVEL_PROCESS_DEFINITION = "process_definition"
TASK_ALERT_BP_ID_LEVEL_ACTIVITY = "activity"

#: 客户端按签名重建：任一相关环境变量变化都必须换新实例（含失败冷却状态）。
_X360_CLIENT_ENV_SIGNATURE = (
    "X360_ENABLED",
    "X360_BASE_URL",
    "X360_PROCESS_DEFINITION_KEY",
    "X360_PROCESS_DEFINITION_ID",
    "X360_APP_ID",
    "X360_AUTH_TOKEN",
    "X360_TIMEOUT_SECONDS",
    "X360_CACHE_TTL_SECONDS",
    "X360_FAILURE_COOLDOWN_SECONDS",
    "ONTOLOGY_APP_ID",
)

_x360_client_lock = threading.Lock()
_x360_client_signature: Optional[tuple] = None
_x360_client: Optional[X360ProcessDefinitionClient] = None


def _x360_client_for_env() -> X360ProcessDefinitionClient:
    """返回与当前环境匹配的 X360 客户端（环境变化即重建，冷却状态随之重置）。"""
    global _x360_client, _x360_client_signature
    signature = tuple(os.environ.get(name, "") for name in _X360_CLIENT_ENV_SIGNATURE)
    with _x360_client_lock:
        if _x360_client is None or _x360_client_signature != signature:
            _x360_client = X360ProcessDefinitionClient.from_env()
            _x360_client_signature = signature
        return _x360_client


def _numeric_id(value: Any) -> Optional[int]:
    """把 X360 的字符串 ID 转成上游要的数字；非数字返回 None（不猜、不截断）。"""
    text = str(value or "").strip()
    return int(text) if text.isdigit() else None


def _task_alert_bp_id_level() -> str:
    level = (os.environ.get(TASK_ALERT_BP_ID_LEVEL_ENV) or "").strip().lower()
    if level == TASK_ALERT_BP_ID_LEVEL_ACTIVITY:
        return TASK_ALERT_BP_ID_LEVEL_ACTIVITY
    return TASK_ALERT_BP_ID_LEVEL_PROCESS_DEFINITION


def _resolve_task_alert_target(
    text: str, explicit_bp_definition_id: Optional[int] = None
) -> dict[str, Any]:
    """解析转督办目标：流程定义 ID、活动与责任人（Spec §5.8 真值表）。

    返回 ``bpDefinitionId`` / ``assignee`` / ``source`` / ``activityId`` /
    ``activityName``；非 ``x360`` 来源时两个活动字段一律为 ``None``（不把关键词猜成
    活动名）。
    """
    # 与既有行为逐字一致：环境默认可以为空（空 -> 端点 422）。
    default_assignee = (os.environ.get("TASK_ALERT_DEFAULT_ASSIGNEE") or "400").strip()
    target: dict[str, Any] = {
        "bpDefinitionId": None,
        "assignee": default_assignee,
        "source": TASK_ALERT_SOURCE_DEFAULT,
        "activityId": None,
        "activityName": None,
    }
    if explicit_bp_definition_id is not None:
        # 显式入参最高优先级：既不覆盖用户意图，也不白跑一次 X360。
        target["bpDefinitionId"] = explicit_bp_definition_id
        target["source"] = TASK_ALERT_SOURCE_REQUEST
        return target
    activity = None
    client = _x360_client_for_env()
    if client.enabled:
        try:
            activity = client.match_activity(text)
        except Exception:  # 防御性：解析意外失败也必须降级，不能把转督办打成 5xx
            logger.warning("x360 task-alert resolution failed", exc_info=True)
            activity = None
    if activity is not None:
        if _task_alert_bp_id_level() == TASK_ALERT_BP_ID_LEVEL_ACTIVITY:
            resolved = _numeric_id(activity.id) or _numeric_id(activity.process_definition_id)
        else:
            resolved = _numeric_id(activity.process_definition_id) or _numeric_id(activity.id)
        if resolved is not None:
            target["bpDefinitionId"] = resolved
            target["activityId"] = activity.id
            target["activityName"] = activity.name
            target["source"] = TASK_ALERT_SOURCE_X360
            if activity.responsible_person:
                target["assignee"] = activity.responsible_person
            return target
    static_id = _match_task_alert_bp_definition(text)
    if static_id is not None:
        target["bpDefinitionId"] = static_id
        target["source"] = TASK_ALERT_SOURCE_STATIC
    return target


def _task_alert_enabled() -> bool:
    """Feature flag; the task-alert integration stays ON by default even when
    the current network cannot reach the upstream service."""
    value = os.environ.get("TASK_ALERT_API_ENABLED")
    if value is None or not value.strip():
        return True
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _task_alert_timeout() -> float:
    try:
        return max(0.5, min(float(os.environ.get("TASK_ALERT_TIMEOUT_SECONDS", "10")), 120.0))
    except ValueError:
        return 10.0


def _parse_task_alert_response(body: str) -> tuple[bool, Optional[str], Optional[str]]:
    """Parse the upstream task-alert response.

    The upstream returns HTTP 200 even for business failures, so success must
    be judged from the JSON body (``success``/``code``). Returns
    ``(success, task_id, error_message)``.
    """
    try:
        data = json.loads(body)
    except (ValueError, json.JSONDecodeError):
        return False, None, "上游返回非 JSON 响应"
    if not isinstance(data, dict):
        return False, None, "上游返回格式异常"
    success_flag = data.get("success", True)
    code = data.get("code")
    if success_flag is False or (code is not None and code not in (200, 0)):
        message = data.get("message") or f"上游业务错误 code={code}"
        return False, None, str(message)
    task_id: Optional[str] = None
    raw = data.get("data")
    if isinstance(raw, str) and raw.strip():
        task_id = raw.strip()
    elif isinstance(raw, dict):
        for inner in ("taskId", "task_id", "id", "orderId", "order_id"):
            value = raw.get(inner)
            if isinstance(value, (str, int)):
                task_id = str(value)
                break
    if task_id is None:
        for key in ("taskId", "task_id", "id", "orderId", "order_id"):
            value = data.get(key)
            if isinstance(value, (str, int)):
                task_id = str(value)
                break
    return True, task_id, None

class TaskAlertCreateRequest(BaseModel):
    title: Optional[str] = None
    content: Optional[str] = None
    assignee: Optional[str] = None
    level: Optional[str] = None
    bpDefinitionId: Optional[str] = None
    clientRequestId: Optional[str] = None


# In-process idempotency keyed by clientRequestId: successes are cached so a
# repeat submission never re-creates a task order; failures are never cached
# so the user can retry. The lock also guards concurrent duplicate requests.
_task_alert_successes: dict[str, dict[str, Any]] = {}
_task_alert_inflight: set[str] = set()
_task_alert_lock = threading.Lock()


@app.post("/api/task-alert/manual-create")
def task_alert_manual_create(req: TaskAlertCreateRequest):
    if not _task_alert_enabled():
        raise HTTPException(403, "任务令接口未启用")
    title = (req.title or "").strip()
    content = (req.content or "").strip()
    if not title:
        raise HTTPException(422, "title 不能为空")
    if not content:
        raise HTTPException(422, "content 不能为空")
    level = (req.level or os.environ.get("TASK_ALERT_DEFAULT_LEVEL") or "WARNING").strip().upper()
    if level not in TASK_ALERT_LEVELS:
        raise HTTPException(422, "level 只允许 ALERT 或 WARNING")
    bp_definition_raw = (req.bpDefinitionId or os.environ.get("TASK_ALERT_DEFAULT_BP_DEFINITION_ID") or "").strip()
    explicit_bp_definition_id: Optional[int] = None
    if bp_definition_raw:
        if not bp_definition_raw.isdigit():
            raise HTTPException(422, "bpDefinitionId 必须是数字")
        explicit_bp_definition_id = int(bp_definition_raw)
    # 只解析一次：同一个结果用于请求体、响应与日志（Spec §5.9）。
    target = _resolve_task_alert_target(f"{title}\n{content}", explicit_bp_definition_id)
    bp_definition_id: Optional[int] = target["bpDefinitionId"]
    assignee = (req.assignee or "").strip() or str(target["assignee"] or "").strip()
    if not assignee:
        raise HTTPException(422, "assignee 不能为空")
    client_request_id = (req.clientRequestId or "").strip()
    api_url = (os.environ.get("TASK_ALERT_API_URL") or "").strip()
    if not api_url:
        raise HTTPException(500, "未配置任务令服务地址(TASK_ALERT_API_URL)")

    with _task_alert_lock:
        if client_request_id and client_request_id in _task_alert_successes:
            return _task_alert_successes[client_request_id]
        if client_request_id and client_request_id in _task_alert_inflight:
            raise HTTPException(409, "任务令创建中,请勿重复提交")
        if client_request_id:
            _task_alert_inflight.add(client_request_id)

    payload = {
        "title": title,
        "content": content,
        "assignee": assignee,
        "level": level,
    }
    if bp_definition_id is not None:
        payload["bpDefinitionId"] = bp_definition_id

    def _finish_failure() -> None:
        if client_request_id:
            with _task_alert_lock:
                _task_alert_inflight.discard(client_request_id)

    try:
        upstream = UpstreamRequest(
            api_url,
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers={"Content-Type": "application/json", "Accept": "application/json"},
            method="POST",
        )
        with urlopen(upstream, timeout=_task_alert_timeout()) as response:
            raw = response.read().decode("utf-8", errors="replace")
        success, task_id, error_message = _parse_task_alert_response(raw)
        if not success:
            _finish_failure()
            logger.warning("task alert upstream business failure")
            raise HTTPException(502, f"任务令服务创建失败:{error_message}")
        result = {
            "ok": True,
            "taskId": task_id,
            "clientRequestId": client_request_id or None,
            # 如实暴露这次督办按哪个流程发的：x360 / static_fallback / default / request。
            "source": target["source"],
            "activityName": target["activityName"],
            "bpDefinitionId": bp_definition_id,
        }
        logger.info(
            "task alert created clientRequestId=%s taskId=%s upstream_status=200 "
            "source=%s activityName=%s bpDefinitionId=%s",
            client_request_id or "-", task_id, target["source"],
            target["activityName"] or "-",
            bp_definition_id if bp_definition_id is not None else "-",
        )
        if client_request_id:
            with _task_alert_lock:
                _task_alert_successes[client_request_id] = result
                _task_alert_inflight.discard(client_request_id)
        return result
    except HTTPError as exc:
        _finish_failure()
        logger.warning("task alert upstream http error code=%s", exc.code)
        raise HTTPException(502, f"任务令服务返回 HTTP {exc.code}")
    except TimeoutError:
        _finish_failure()
        logger.warning("task alert upstream timeout")
        raise HTTPException(504, "任务令服务超时")
    except URLError as exc:
        _finish_failure()
        reason = getattr(exc, "reason", None)
        logger.warning("task alert upstream connection failure")
        raise HTTPException(502, f"任务令服务连接失败:{reason or '网络不可达'}")
    except OSError as exc:
        _finish_failure()
        logger.warning("task alert upstream os error")
        raise HTTPException(502, f"任务令服务连接失败:{exc}")


# ---------------------------------------------------------------------------
# Report-analysis mode (PDF/Word upload + Q&A)
# ---------------------------------------------------------------------------


class ReportActivate(BaseModel):
    # `report_ids` is the canonical multi-report field; `report_id`
    # remains for backward compatibility with the single-report client.
    # If both are sent, `report_ids` wins.
    report_ids: Optional[list[str]] = None
    report_id: Optional[str] = None
    # Default to True — users nearly always want DB cross-checking; pure
    # mode is the exception, not the rule.
    with_db: bool = True
    session_id: Optional[str] = None
    resume_conversation_id: Optional[str] = None
    preserve_context: bool = False

    def resolve_ids(self) -> list[str]:
        if self.report_ids:
            ids = [r for r in self.report_ids if r]
        elif self.report_id:
            ids = [self.report_id]
        else:
            ids = []
        # Preserve order, drop duplicates.
        seen: set[str] = set()
        out: list[str] = []
        for rid in ids:
            if rid in seen:
                continue
            seen.add(rid)
            out.append(rid)
        return out


class ReportConfigUpdate(BaseModel):
    with_db: bool
    session_id: Optional[str] = None


class ReportAttachments(BaseModel):
    session_id: str
    report_ids: list[str]
    with_db: bool = True
    from_mode: Literal["data", "report"]


def _report_context_state(session_id: Optional[str]) -> tuple[Optional[WebSession], list[str], bool]:
    key = _session_key(session_id)
    if not key:
        return STATE.report_session, STATE.active_report_ids, STATE.report_with_db
    return (
        STATE.report_sessions.get(key),
        list(STATE.report_ids_by_session.get(key, [])),
        STATE.report_db_by_session.get(key, True),
    )


def _set_report_context(
    session_id: Optional[str], session: Optional[WebSession], ids: list[str], with_db: bool,
) -> None:
    key = _session_key(session_id)
    if not key:
        STATE.report_session = session
        STATE.active_report_ids = list(ids)
        STATE.report_with_db = with_db
        return
    if session is None:
        STATE.report_sessions.pop(key, None)
    else:
        STATE.report_sessions[key] = session
    STATE.report_ids_by_session[key] = list(ids)
    STATE.report_db_by_session[key] = with_db


@app.post("/api/report/upload")
async def report_upload(file: UploadFile = File(...)) -> JSONResponse:
    """Receive one PDF/Word/Markdown file, parse it, stash it in the report store."""
    store = _require_report_store()
    filename = file.filename or ""
    if not filename:
        raise HTTPException(400, "missing filename")
    ext = os.path.splitext(filename)[1].lower()
    if ext not in {".pdf", ".docx", ".md", ".markdown"}:
        raise HTTPException(400, f"不支持的文件类型: {ext}  (仅支持 .pdf / .docx / .md / .markdown)")
    avail = parser_availability()
    if ext == ".pdf" and not avail.get("pdf"):
        raise HTTPException(500, "服务器未安装 pymupdf,无法解析 PDF。请 `pip install pymupdf`")
    if ext == ".docx" and not avail.get("docx"):
        raise HTTPException(500, "服务器未安装 python-docx,无法解析 Word。请 `pip install python-docx`")

    data = await file.read()
    try:
        record = await run_in_threadpool(store.save, filename=filename, data=data)
    except ReportStorageUnavailable:
        raise
    except ValueError as e:
        raise HTTPException(400, str(e))
    except Exception as e:
        raise HTTPException(500, f"解析失败: {type(e).__name__}: {e}")
    return JSONResponse(record.to_dict())


@app.get("/api/report/list")
def report_list() -> JSONResponse:
    store = _require_report_store()
    items = [r.to_dict() for r in store.list()]
    return JSONResponse({"items": items})


@app.delete("/api/report/{rid}")
def report_delete(rid: str) -> JSONResponse:
    store = _require_report_store()
    ok = store.delete(rid)
    # If the deleted report is in the active list, drop it. When the list
    # becomes empty, blow away the session — there's nothing left to
    # answer questions against, and the system prompt would carry stale
    # references to deleted files otherwise.
    if rid in STATE.active_report_ids:
        _supersede_session("report", "")
        STATE.active_report_ids = [r for r in STATE.active_report_ids if r != rid]
        if STATE.active_report_ids:
            STATE.report_session = _build_report_session(
                STATE.active_report_ids, STATE.report_with_db,
            )
        else:
            STATE.report_session = None
    # The uploaded report store is shared, while report conversations are
    # session-scoped. Remove the deleted report from every browser context so
    # no user keeps a prompt referencing a file that no longer exists.
    for key, active_ids in list(STATE.report_ids_by_session.items()):
        if rid not in active_ids:
            continue
        remaining = [item for item in active_ids if item != rid]
        _supersede_session("report", key)
        with_db = STATE.report_db_by_session.get(key, True)
        session = (
            _build_report_session(remaining, with_db, _source_for_session(key), key)
            if remaining else None
        )
        _set_report_context(key, session, remaining, with_db)
    return JSONResponse({"ok": ok})


def _record_to_summary(rec: dict) -> dict:
    """The slim record shape the frontend consumes (no full text/tables)."""
    return {
        "id": rec["id"],
        "filename": rec.get("filename"),
        "ext": rec.get("ext"),
        "page_count": rec.get("page_count"),
        "tables_count": rec.get("tables_count"),
        "text_length": rec.get("text_length"),
        "uploaded_at": rec.get("uploaded_at"),
        "preview": rec.get("preview"),
    }


@app.get("/api/report/status")
def report_status(session_id: str = "") -> JSONResponse:
    return JSONResponse(_report_status_payload(session_id))


def _report_status_payload(session_id: str) -> dict[str, Any]:
    session, active_ids, with_db = _report_context_state(session_id)
    actives: list[dict] = []
    if STATE.report_store:
        for rid in active_ids:
            rec = STATE.report_store.get(rid)
            if rec:
                actives.append(_record_to_summary(rec))
    # Backward-compat: keep `active_report` as the first one so older
    # clients don't break; new clients should read `active_reports`.
    legacy_active = actives[0] if actives else None
    return {
        "active_reports": actives,
        "active_report": legacy_active,
        "with_db": with_db,
        "has_session": session is not None,
    }


@app.post("/api/report/activate")
def report_activate(req: ReportActivate) -> JSONResponse:
    """Bind the given report(s) to a fresh report-analyst session."""
    store = _require_report_store()
    ids = req.resolve_ids()
    if not ids:
        raise HTTPException(400, "请至少提供一个 report_id")
    if len(ids) > MAX_ACTIVE_REPORTS:
        raise HTTPException(
            400,
            f"一次最多激活 {MAX_ACTIVE_REPORTS} 份报表(已选 {len(ids)} 份)",
        )

    records: list[dict] = []
    for rid in ids:
        rec = store.get_for_activation(rid)
        if not rec:
            raise HTTPException(404, f"report not found: {rid}")
        records.append(rec)
    actives = [_record_to_summary(record) for record in records]

    previous, _, _ = _report_context_state(req.session_id)
    history = None
    if req.resume_conversation_id:
        history = _load_conversation_record(_require_conversation_store(), req.resume_conversation_id)
        if not history or history.get("mode") != "report":
            raise HTTPException(404, "未找到报表会话")
    # Activating a new report replaces the report session: invalidate any
    # running report turn before the swap.
    _supersede_session("report", _session_key(req.session_id))
    source = _source_for_session(req.session_id)
    session = _build_report_session(ids, req.with_db, source, req.session_id, records)
    if history is not None:
        _restore_session_transcript(session, history.get("messages") or [], history.get("first_user_question"), history.get("analysis_context"))
    elif previous is not None and req.preserve_context:
        _restore_session_transcript(session, previous.messages, previous.first_user_question, _session_analysis_context(previous))
    _set_report_context(req.session_id, session, ids, req.with_db)

    return JSONResponse({
        "ok": True,
        "active_reports": actives,
        # Backward-compat — first report as the legacy "single active".
        "active_report": actives[0] if actives else None,
        "with_db": req.with_db,
    })


def _switch_workbench_report_context(
    key: str,
    from_mode: Literal["data", "report"],
    report_ids: list[str],
    with_db: bool,
    build_report: Optional[Callable[[], WebSession]],
    active_reports: list[dict],
) -> JSONResponse:
    """Switch executors for the same conversation while retaining its messages."""
    if not key:
        raise HTTPException(400, "会话标识不能为空")
    data_lease = _guard_mutation("data", key)
    if data_lease is None:
        return _busy_response(key)
    report_lease = _guard_mutation("report", key)
    if report_lease is None:
        _release_guard("data", key, data_lease)
        return _busy_response(key)
    try:
        report_session, _, _ = _report_context_state(key)
        if (from_mode == "report") != (report_session is not None):
            raise HTTPException(409, "附件上下文已变化，请重新打开会话。")
        previous = _session_for_mode(from_mode, key)
        target = build_report() if build_report else _ensure_session(key)
        if previous is not None and target is not previous:
            _restore_session_transcript(target, previous.messages, previous.first_user_question, _session_analysis_context(previous))
            if hasattr(target, "restore_recovery_state"):
                target.restore_recovery_state(None)
        target.unavailable_report_context = None
        _set_report_context(key, target if build_report else None, report_ids, with_db)
        _supersede_session("report", key)
        _supersede_session("data", key)
        return JSONResponse({
            "ok": True,
            "active_reports": active_reports,
            "with_db": with_db,
            "has_session": build_report is not None,
        })
    finally:
        _release_guard("report", key, report_lease)
        _release_guard("data", key, data_lease)


@app.put("/api/report/attachments")
def update_report_attachments(req: ReportAttachments) -> JSONResponse:
    key = _session_key(req.session_id)
    ids = list(dict.fromkeys(req.report_ids))
    if len(ids) > MAX_ACTIVE_REPORTS:
        raise HTTPException(400, f"一次最多激活 {MAX_ACTIVE_REPORTS} 份报表")
    active_reports = []
    build_report = None
    if ids:
        store = _require_report_store()
        records = []
        for rid in ids:
            record = store.get_for_activation(rid)
            if not record:
                raise HTTPException(404, f"report not found: {rid}")
            records.append(record)
            active_reports.append(_record_to_summary(record))
        build_report = lambda: _build_report_session(ids, req.with_db, _source_for_session(key), key, records)
    return _switch_workbench_report_context(key, req.from_mode, ids, req.with_db, build_report, active_reports)


@app.put("/api/report/config")
def report_config(req: ReportConfigUpdate) -> JSONResponse:
    """Flip the 启用数据库查询 switch without discarding the chat history.

    Rebuilds BOTH the tool whitelist AND the availability-marker header so
    the agent doesn't see a mismatch (stale header said 'disabled' while
    the new tool list includes Ontology-FactQuery — which was the original bug).
    """
    session, active_ids, _ = _report_context_state(req.session_id)
    if session is None:
        raise HTTPException(400, "No active report session")
    lease = _guard_mutation("report", _session_key(req.session_id))
    if lease is None:
        return _busy_response(str(req.session_id or ""))
    try:
        with_db = bool(req.with_db)
        new_tools = REPORT_DB_TOOLS if with_db else REPORT_PURE_TOOLS
        session.set_tools_override(new_tools)
        if active_ids and STATE.report_store is not None:
            recs = [STATE.report_store.get(rid) for rid in active_ids]
            recs = [r for r in recs if r]
            if recs:
                session.set_context_header(
                    _report_context_header(recs, with_db)
                )
        elif not active_ids:
            availability = "enabled" if with_db else "disabled"
            session.set_context_header(f"# 任务类型: 标准报表生成\n# 数据库工具可用性: {availability}")
        _set_report_context(req.session_id, session, active_ids, with_db)
        return JSONResponse({"ok": True, "with_db": with_db})
    finally:
        _release_guard("report", _session_key(req.session_id), lease)


@app.post("/api/report/session/reset")
def report_session_reset(session_id: str = "", clear_reports: bool = False) -> JSONResponse:
    """Clear report chat history, optionally detaching the active reports."""
    _, active_ids, with_db = _report_context_state(session_id)
    _supersede_session("report", _session_key(session_id))
    if clear_reports:
        _set_report_context(session_id, None, [], with_db)
        return JSONResponse({"ok": True, "active_reports": []})
    session = None
    if active_ids:
        session = _build_report_session(
            active_ids, with_db, _source_for_session(session_id), session_id,
        )
    _set_report_context(session_id, session, active_ids, with_db)
    return JSONResponse({"ok": True})


@app.post("/api/report/generate")
def report_generate(session_id: str = "", from_mode: Optional[Literal["data", "report"]] = None) -> JSONResponse:
    """Start a report-GENERATION session — runs IN report mode on the
    report-generator agent (ontology + DB tools), not bound to any
    uploaded report. The wizard sends the report config as the first
    chat message; the agent searches data and assembles the report.
    """
    if from_mode is not None:
        key = _session_key(session_id)
        return _switch_workbench_report_context(key, from_mode, [], True, lambda: _build_report_generator(key), [])
    session = _build_report_generator(session_id)
    _supersede_session("report", _session_key(session_id))
    _set_report_context(session_id, session, [], True)
    return JSONResponse({"ok": True})


def _build_report_generator(session_id: str) -> WebSession:
    source = _source_for_session(session_id)
    if source.ontology_store is None:
        raise HTTPException(500, "Server not configured; call configure() first.")
    reg = get_agent_def_registry()
    gen_agent = reg.get(REPORTGEN_AGENT_NAME)
    if gen_agent is None:
        raise HTTPException(
            500,
            f"Agent '{REPORTGEN_AGENT_NAME}' not found — 请在添加 "
            f".claude/agents/{REPORTGEN_AGENT_NAME}.md 后重启服务。",
        )
    doris = _doris_http_conn(source.doris_api_url, source.doris_database, source.remote_ontology) if source.use_doris else None
    executors = build_source_executors(source.ontology_store, source.db_path, doris=doris, remote_ontology=source.remote_ontology)
    return WebSession(
        cwd=STATE.cwd,
        agent_def=gen_agent,
        ontology_store=source.ontology_store,
        tools_override=REPORT_DB_TOOLS,
        context_header="# 任务类型: 标准报表生成\n# 数据库工具可用性: enabled",
        role_block=_role_block(session_id),
        ontology_backend=("remote" if source.ontology_backend in {"remote", "production"} else "local"),
        ontology_repository_id=(source.remote_ontology.repository_id if source.remote_ontology else ""),
        tool_executors=executors,
    )


def _llm_complete(
    system_prompt: str,
    user_text: str,
    max_tokens: int = 3000,
    temperature: float = 0.3,
) -> str:
    """One-shot LLM completion — no tools, no agent loop. Returns the
    concatenated text. Raises RuntimeError on a provider error."""
    cfg = get_llm_config()
    chunks: list[str] = []
    for evt in stream_message(
        messages=[{"role": "user", "content": user_text}],
        system_prompt=system_prompt,
        allowed_tools=None,
        model_key=cfg.model_key,
        max_tokens=max_tokens,
        temperature=temperature,
        thinking=False,
    ):
        etype = evt.get("type")
        if etype == "text_delta":
            chunks.append(evt.get("text", ""))
        elif etype == "error":
            raise RuntimeError(evt.get("error", "LLM provider error"))
    return "".join(chunks).strip()


def _parse_json_object(raw: str) -> Optional[dict]:
    """Best-effort: extract the first {...} JSON object from an LLM reply."""
    s = (raw or "").strip()
    if s.startswith("```"):
        s = s.split("\n", 1)[1] if "\n" in s else s
        if s.rstrip().endswith("```"):
            s = s.rstrip()[:-3]
    a, b = s.find("{"), s.rfind("}")
    if a < 0 or b <= a:
        return None
    try:
        obj = json.loads(s[a:b + 1])
        return obj if isinstance(obj, dict) else None
    except Exception:
        return None


@app.post("/api/report/compose")
def report_compose(req: ReportComposeRequest) -> JSONResponse:
    """One LLM call: integrate the dashboard content blocks into a formal
    report-document structure — title, executive summary, and a sectioned
    table-of-contents with a per-section intro paragraph. The frontend
    then assembles the Word doc, interleaving the real tables/charts."""
    blocks = req.blocks or []
    if not blocks:
        raise HTTPException(400, "no content blocks to compose")

    lines = []
    for b in blocks:
        c = " ".join((b.content or "").split())
        if len(c) > 600:
            c = c[:600] + "…"
        lines.append(
            f"[{b.idx}] 类型={b.kind} 标题={b.title or '(无)'} 内容={c or '(无)'}"
        )
    manifest = "\n".join(lines)

    system_prompt = (
        "你是一名资深报表编辑。用户会给你一份报表的「内容块清单」"
        "(每块有编号、类型 text/table/chart、标题、内容摘要)。"
        "请把这些内容块整合成一份正式报表文档的结构,并**只输出 JSON**"
        "(不要 markdown 代码围栏、不要任何额外文字)。\n\n"
        "JSON 结构:\n"
        '{\n'
        '  "title": "报表标题(简洁专业)",\n'
        '  "summary": "执行摘要,150-300字,综述核心情况与结论",\n'
        '  "sections": [\n'
        '    {"heading": "一、章节标题", "intro": "本节简介段落,60-150字",'
        ' "blocks": [内容块编号数组]}\n'
        '  ]\n'
        "}\n\n"
        "规则:章节 3-6 个,按主题归类;每个内容块必须且只能归入一个章节的 "
        "blocks;blocks 用清单里的编号;heading 带「一、二、三、」序号;"
        "不要编造清单里没有的数据。"
    )
    user_text = (
        f"报表内容块清单(共 {len(blocks)} 块):\n{manifest}\n\n"
        "请把以上内容整合为报表文档结构,按要求只输出 JSON。"
    )
    try:
        raw = _llm_complete(system_prompt, user_text, max_tokens=3000)
    except Exception as e:
        raise HTTPException(502, f"大模型调用失败: {e}")
    plan = _parse_json_object(raw)
    if not plan or not isinstance(plan.get("sections"), list):
        raise HTTPException(502, "大模型未返回可解析的报表结构")
    return JSONResponse(plan)


@app.post("/api/report/chat")
def report_chat(req: ChatRequest):
    session = _session_for_mode("report", req.session_id)
    if session is None:
        raise HTTPException(400, "No active report session — activate a report first")
    message = (req.message or "").strip()
    if not message:
        raise HTTPException(400, "empty message")
    try:
        slot, lease, turn_id, ticket, cancel = _begin_turn("report", req.session_id)
    except HTTPException as exc:
        return _turn_guard_json_response(exc)
    return _run_turn_stream(
        session,
        session.generate_turn(message, req.visible_user_text),
        slot, lease, turn_id, ticket, cancel,
    )


@app.post("/api/report/choice")
def report_choice(req: ChoiceRequest):
    session = _session_for_mode("report", req.session_id)
    if session is None or not session.pending_tool_use_id:
        raise HTTPException(400, "No pending user choice")
    ids, labels = req.normalized()
    try:
        slot, lease, turn_id, ticket, cancel = _begin_turn("report", req.session_id)
    except HTTPException as exc:
        return _turn_guard_json_response(exc)
    return _run_turn_stream(
        session,
        session.continue_with_choice(ids, labels),
        slot, lease, turn_id, ticket, cancel,
    )


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _build_cockpit_analysis_session(key: str, context: Optional[dict]) -> WebSession:
    from open_claude.skills.frontmatter import parse_frontmatter
    from ..analysis360.ontology import REPOSITORY_ID
    from ..analysis360.source import RegisteredAnalysisSource
    from ..tools.registered_ontology import build_registered_executors

    agent_def = get_agent_def_registry().get("bi-analyst")
    if agent_def is None:
        raise HTTPException(500, "储能分析未配置：缺少 bi-analyst Agent 定义")
    source = RegisteredAnalysisSource(handoff=context or None)
    executors = build_registered_executors(source)
    shared_presentation = {"AskUser", "TableGenerate", "ChartGenerate", "ChartGenerateMultiDim"}
    allowed = [name for name in agent_def.tools or [] if name in executors or name in shared_presentation]
    skill_path = Path(__file__).resolve().parents[2] / ".claude" / "skills" / "cockpit-business-analysis" / "SKILL.md"
    _, guidance = parse_frontmatter(skill_path.read_text(encoding="utf-8"))
    header = (
        f"# 当前数据源：{source.config['ontology']}（{source.config['version']}）\n"
        "储能会话只使用服务端登记的本体和只读数据库。"
        "本节的业务口径与取数规则用于本会话，覆盖通用提示里的财务角色、数据源和手写 SQL 示例。\n\n"
        + guidance
    )
    session = WebSession(
        cwd=STATE.cwd,
        agent_def=agent_def,
        tools_override=allowed,
        ontology_store=None,
        context_header=header,
        role_block=_role_block(key),
        ontology_backend="registered",
        ontology_repository_id=REPOSITORY_ID,
        tool_executors=executors,
    )
    session.enforce_tool_allowlist = True
    session.registered_source = source
    return session


def _ensure_analysis360_session(session_id: Optional[str], context: dict) -> WebSession:
    """Make ``session_id`` a 360 session for the handed-over clause."""
    key = _session_key(session_id)
    _reap_idle_sessions()
    session = _build_cockpit_analysis_session(key, context)
    with STATE.registry_lock:
        if key:
            STATE.sessions[key] = session
            _LEGACY_COCKPIT_HANDOFFS[key] = context
        else:
            STATE.session = session
            _LEGACY_COCKPIT_HANDOFFS[""] = context
        STATE.session_slots.ensure(_slot_key("data", key))
    return session


def _ensure_session(session_id: Optional[str] = None) -> WebSession:
    key = _session_key(session_id)
    _reap_idle_sessions()
    with STATE.registry_lock:
        existing = STATE.sessions.get(key) if key else STATE.session
        if existing is not None:
            STATE.session_slots.ensure(_slot_key("data", key)).touch()
            return existing
        analysis360_context = _LEGACY_COCKPIT_HANDOFFS.get(key)
    if key in _LEGACY_COCKPIT_HANDOFFS:
        # The 360 session object was reaped; the id stays a 360 session.
        session = _build_cockpit_analysis_session(key, analysis360_context)
        with STATE.registry_lock:
            if key:
                STATE.sessions.setdefault(key, session)
                session = STATE.sessions[key]
            else:
                STATE.session = STATE.session or session
                session = STATE.session
            STATE.session_slots.ensure(_slot_key("data", key))
        return session
    # Not present.  Build outside the registry lock (never hold it across
    # executor registration / any slow work), then re-check: two concurrent
    # first requests may both build, but only one instance wins the registry
    # and both callers receive that same instance.
    source = _source_for_session(key)
    if not STATE.agent_def or source.ontology_store is None:
        raise HTTPException(500, "Server not configured; call configure() first.")
    try:
        doris = (
            _doris_http_conn(source.doris_api_url, source.doris_database, source.remote_ontology)
            if source.use_doris else None
        )
    except ValueError as exc:
        raise HTTPException(500, f"数据源配置无效: {exc}") from exc
    executors = build_source_executors(
        source.ontology_store,
        source.db_path,
        doris=doris,
        remote_ontology=source.remote_ontology,
    )
    tools_override = None
    headers: list[str] = []
    from ..workbench_pg import SOURCE_VALUE as PG_SOURCE, config as pg_config
    if source.db_path == PG_SOURCE:
        headers.append("# 当前数据源：本地Excel本体 + PostgreSQL；schema=" + pg_config().schema
                       + "。使用PostgreSQL语法；先查表和字段，不使用SQLite PRAGMA或MySQL DATE_FORMAT，不调用远程本体平台。")
    if source.remote_ontology is not None:
        headers.append(
            "# 当前原子数据源\n"
            f"- repository_id: {source.remote_ontology.repository_id}\n"
            f"- namespace: {source.ontology_namespace or source.remote_ontology.namespace}\n"
            f"- doris_database: {source.doris_database}"
        )
    if source.retrieval_mode == "graph":
        base = list(STATE.agent_def.tools or [])
        tools_override = base + [t for t in GRAPH_TOOL_NAMES if t not in base]
        headers.append(GRAPH_MODE_SOP)
    session = WebSession(
        cwd=STATE.cwd,
        agent_def=STATE.agent_def,
        ontology_store=source.ontology_store,
        tools_override=tools_override,
        context_header="\n\n".join(headers) or None,
        role_block=_role_block(key),
        ontology_backend=("remote" if source.ontology_backend in {"remote", "production"} else "local"),
        ontology_repository_id=(source.remote_ontology.repository_id if source.remote_ontology else ""),
        tool_executors=executors,
    )
    with STATE.registry_lock:
        existing = STATE.sessions.get(key) if key else STATE.session
        if existing is not None:
            return existing
        if key:
            STATE.sessions[key] = session
        else:
            STATE.session = session
        STATE.session_slots.ensure(_slot_key("data", key))
    return session


def _langgraph_experiment_enabled() -> bool:
    """Whether the opt-in LangGraph side path may be called.

    ``CHATBI_AGENT_ENGINE`` is accepted for developer convenience, but the
    explicit experiment switch is preferred because it cannot be confused with
    a future process-wide default-engine migration.
    """
    raw = str(os.environ.get(LANGGRAPH_EXPERIMENT_ENV, "")).strip().lower()
    if raw in _TRUE_ENV_VALUES:
        return True
    from ..experimental.factory import LANGGRAPH_ENGINES, engine_name

    return engine_name() in LANGGRAPH_ENGINES


def _require_langgraph_experiment() -> None:
    if not _langgraph_experiment_enabled():
        raise HTTPException(404, "experimental LangGraph engine is disabled")


def _experimental_source_for_session(session_id: Optional[str]) -> Any:
    """Return a source snapshot owned only by the experimental session.

    The production ``source_contexts`` registry is intentionally not used:
    switching a data source for a legacy session must not mutate the source of
    an already-running experimental comparison, and vice versa.
    """
    key = _session_key(session_id)
    with STATE.registry_lock:
        source = STATE.experimental_source_contexts.get(key)
        if source is None:
            source = _snapshot_source()
            STATE.experimental_source_contexts[key] = source
        return source


def _build_experimental_session(key: str, source: Any) -> WebSession:
    """Build one LangGraph session with the same production wiring as data."""
    if not STATE.agent_def or source.ontology_store is None:
        raise HTTPException(500, "Server not configured; call configure() first.")
    try:
        doris = (
            _doris_http_conn(source.doris_api_url, source.doris_database, source.remote_ontology)
            if source.use_doris else None
        )
    except ValueError as exc:
        raise HTTPException(500, f"数据源配置无效: {exc}") from exc
    executors = build_source_executors(
        source.ontology_store,
        source.db_path,
        doris=doris,
        remote_ontology=source.remote_ontology,
    )
    tools_override = None
    headers: list[str] = []
    if source.remote_ontology is not None:
        headers.append(
            "# 当前原子数据源\n"
            f"- repository_id: {source.remote_ontology.repository_id}\n"
            f"- namespace: {source.ontology_namespace or source.remote_ontology.namespace}\n"
            f"- doris_database: {source.doris_database}"
        )
    if source.retrieval_mode == "graph":
        base = list(STATE.agent_def.tools or [])
        tools_override = base + [t for t in GRAPH_TOOL_NAMES if t not in base]
        headers.append(GRAPH_MODE_SOP)
    from ..experimental.factory import resolve_session_class

    session_cls = resolve_session_class("langgraph")
    return session_cls(
        cwd=STATE.cwd,
        agent_def=STATE.agent_def,
        ontology_store=source.ontology_store,
        tools_override=tools_override,
        context_header="\n\n".join(headers) or None,
        role_block=_role_block(key),
        ontology_backend=("remote" if source.ontology_backend in {"remote", "production"} else "local"),
        ontology_repository_id=(source.remote_ontology.repository_id if source.remote_ontology else ""),
        tool_executors=executors,
    )


def _ensure_experimental_session(session_id: Optional[str] = None) -> WebSession:
    """Return the isolated LangGraph session for ``session_id``."""
    _require_langgraph_experiment()
    key = _session_key(session_id)
    _reap_idle_sessions()
    with STATE.registry_lock:
        existing = STATE.experimental_sessions.get(key)
        if existing is not None:
            STATE.session_slots.ensure(_slot_key(EXPERIMENTAL_LANGGRAPH_MODE, key)).touch()
            return existing
    source = _experimental_source_for_session(key)
    session = _build_experimental_session(key, source)
    with STATE.registry_lock:
        existing = STATE.experimental_sessions.get(key)
        if existing is not None:
            return existing
        STATE.experimental_sessions[key] = session
        STATE.session_slots.ensure(_slot_key(EXPERIMENTAL_LANGGRAPH_MODE, key))
    return session


def _experimental_session_for_choice(session_id: Optional[str]) -> Optional[WebSession]:
    key = _session_key(session_id)
    with STATE.registry_lock:
        return STATE.experimental_sessions.get(key)


def _require_report_store() -> ReportStore:
    if STATE.report_store is None:
        raise HTTPException(500, "Server not configured; call configure() first.")
    return STATE.report_store


def _report_context_header(recs: list[dict], with_db: bool) -> str:
    """Render the `# 当前报表 ... # 数据库工具可用性: ...` header block.

    For multi-report sessions, list every active report numbered so the
    agent can refer to them as "报表 1 · filename" / "报表 2 · filename"
    in answers. The `with_db` marker stays on its own final line so both
    fresh-session creation and the mid-session toggle endpoint emit the
    SAME footer — flipping the checkbox must not desync the availability
    marker from the tool list.
    """
    n = len(recs)
    if n == 1:
        rec = recs[0]
        body = (
            f"- 文件名: {rec.get('filename')}\n"
            f"- 页数: {rec.get('page_count')}\n"
            f"- 表格数: {rec.get('tables_count')}\n"
            f"- 文本长度: {rec.get('text_length')} 字符"
        )
    else:
        lines = [f"共 {n} 份报表(回答时请用「报表 N · 文件名」前缀引用):"]
        for i, rec in enumerate(recs, 1):
            lines.append(
                f"- 报表 {i} · {rec.get('filename')} "
                f"({rec.get('page_count')} 页 / {rec.get('tables_count')} 表 / "
                f"{rec.get('text_length')} 字)"
            )
        body = "\n".join(lines)
    return (
        f"# 当前报表\n\n{body}\n"
        f"\n# 数据库工具可用性: {'enabled' if with_db else 'disabled'}"
    )


def _build_multi_report_block(records: list[dict]) -> str:
    """Concatenate prompt blocks for multiple reports under the same budget.

    The total character budget (TOTAL_REPORT_CHARS) is split evenly across
    all selected reports so a 5-report selection doesn't blow the context.
    Each section gets a `## 报表 N · filename` header so the agent can
    reference them unambiguously.
    """
    per_report = max(2_000, TOTAL_REPORT_CHARS // max(1, len(records)))
    sections: list[str] = []
    for i, record in enumerate(records, 1):
        block = report_prompt_block(record, per_report) or "(本报表内容为空)"
        fname = record.get("filename") or record["id"]
        header = f"## 报表 {i} · {fname}\n"
        sections.append(header + block)
    return "\n\n---\n\n".join(sections)


def _build_report_session(
    report_ids: list[str],
    with_db: bool,
    source: Any = None,
    session_id: Optional[str] = None,
    records: Optional[list[dict]] = None,
) -> WebSession:
    """Create a fresh WebSession bound to the given report list + DB flag."""
    source = source or STATE
    if source.ontology_store is None or not STATE.report_store:
        raise HTTPException(500, "Server not configured; call configure() first.")
    if not report_ids:
        raise HTTPException(400, "report_ids is empty")
    if len(report_ids) > MAX_ACTIVE_REPORTS:
        raise HTTPException(
            400,
            f"一次最多激活 {MAX_ACTIVE_REPORTS} 份报表(传入 {len(report_ids)} 份)",
        )
    reg = get_agent_def_registry()
    report_agent = reg.get(REPORT_AGENT_NAME)
    if report_agent is None:
        raise HTTPException(
            500,
            f"Agent '{REPORT_AGENT_NAME}' not found — please restart the server after "
            f"adding .claude/agents/{REPORT_AGENT_NAME}.md",
        )
    if records is None:
        records = []
        for rid in report_ids:
            rec = STATE.report_store.get(rid)
            if not rec:
                raise HTTPException(404, f"report not found: {rid}")
            records.append(rec)

    report_block = _build_multi_report_block(records)
    header = _report_context_header(records, with_db)
    tools = REPORT_DB_TOOLS if with_db else REPORT_PURE_TOOLS
    doris = (
        _doris_http_conn(source.doris_api_url, source.doris_database, source.remote_ontology)
        if source.use_doris else None
    )
    executors = build_source_executors(
        source.ontology_store,
        source.db_path,
        doris=doris,
        remote_ontology=source.remote_ontology,
    )
    return WebSession(
        cwd=STATE.cwd,
        agent_def=report_agent,
        ontology_store=source.ontology_store,
        tools_override=tools,
        report_context_block=report_block,
        context_header=header,
        role_block=_role_block(session_id),
        ontology_backend=("remote" if source.ontology_backend in {"remote", "production"} else "local"),
        ontology_repository_id=(source.remote_ontology.repository_id if source.remote_ontology else ""),
        tool_executors=executors,
    )


# ---------------------------------------------------------------------------
# Remote MCP endpoint (Fuxi / Streamable HTTP)
# ---------------------------------------------------------------------------
# The endpoint exposes the same source-bound executors as the web chat.  It is
# mounted last so every helper above is defined; no circular import is needed.
from .mcp_endpoint import build_mcp_router  # noqa: E402

_analysis_task_service = None
_analysis_task_service_lock = threading.RLock()


def _delegated_analysis_events(task_id, question, cancel):
    # A task may never attach to a browser's conversation or override its source.
    key = "delegated-" + task_id
    session = None
    try:
        session = _ensure_session(key)
        # Delegation is analysis-only: write actions require a separate user click.
        from open_claude.tools import get_filtered_tool_schemas
        forbidden = {"RiskItemCreate", "TaskOrderCreate", "Bash", "Write", "Edit", "Skill"}
        allowed = session.allowed_tools
        if allowed is None:
            allowed = [tool["name"] for tool in get_filtered_tool_schemas()]
        session.set_tools_override([name for name in allowed if name not in forbidden])
        session.enforce_tool_allowlist = True
        slot, lease, turn_id, ticket, _ = _begin_turn(
            "data", key, cancel_event=cancel,
            principal_session_id="delegated-analysis",
        )
        with _turn_execution_scope(session, slot, lease, turn_id, ticket, cancel):
            for event in _annotate_events(session.generate_turn(question), turn_id=turn_id, generation=lease.generation):
                yield event
            if session.pending_tool_use_id:
                yield {"type": "needs_input", "message": "分析需要用户补充信息；请根据澄清内容重新提交问题。"}
    finally:
        with STATE.registry_lock:
            if STATE.sessions.get(key) is session:
                STATE.sessions.pop(key, None)
            STATE.source_contexts.pop(key, None)


def _get_analysis_task_service():
    global _analysis_task_service
    from ..runtime.tasks import TaskService
    with _analysis_task_service_lock:
        if _analysis_task_service is None:
            if not STATE.cwd or STATE.agent_def is None:
                raise HTTPException(503, "Analytics 尚未配置")
            _analysis_task_service = TaskService(
                Path(STATE.cwd) / "dataset" / "analysis_tasks" / "tasks.sqlite3",
                _delegated_analysis_events,
            )
            _analysis_task_service.cwd = STATE.cwd
        return _analysis_task_service


def _close_analysis_task_service():
    global _analysis_task_service
    with _analysis_task_service_lock:
        service = _analysis_task_service
        _analysis_task_service = None
    if service is not None:
        service.close()


app.router.add_event_handler("shutdown", _close_analysis_task_service)


app.include_router(build_mcp_router(
    get_source=lambda: _source_for_session(None),
    build_doris=_doris_http_conn,
    get_cwd=lambda: STATE.cwd or os.getcwd(),
    task_service_factory=_get_analysis_task_service,
))


# V3 cockpit has an isolated source adapter and append-preserving POC history.
from ..cockpit.router import build_cockpit_router  # noqa: E402

def _cockpit_main_context(req):
    # One resolver serves the page, the manual refresh and the scheduled
    # refresh, so snapshot ids and evidence fingerprints cannot diverge.
    from ..cockpit.dashboard_source import page_analysis_context
    from ..cockpit.ap_gateway import data_mode
    from ..cockpit.store import Store
    if STATE.agent_def is None:
        raise HTTPException(503,'主服务未配置分析Agent')
    try:
        return page_analysis_context(
            req.model_dump(),
            Store(Path(STATE.cwd or os.getcwd())/'dataset/cockpit/history.sqlite3'),
            data_mode=data_mode())
    except (ValueError, TypeError) as exc:
        raise HTTPException(422,str(exc)) from exc


@contextmanager
def _cockpit_main_turn(context,cancel):
    import uuid
    from ..cockpit.main_service import analysis_question
    key='cockpit-main-'+uuid.uuid4().hex
    session=None
    slot=lease=ticket=None
    try:
        from ..cockpit.dashboard_source import material, receipt_material, executor, TOOL, SCHEMA
        from ..cockpit.store import Store
        from ..cockpit.cards import TOOL as DELIVERY_TOOL, SCHEMA as DELIVERY_SCHEMA, REPAIR_TOOL, REPAIR_SCHEMA, install_delivery
        from open_claude.tools import register_tool
        live=context['snapshotId'].startswith('ap-')
        fingerprint,selected=(receipt_material(context,Store(Path(STATE.cwd or os.getcwd())/'dataset/cockpit/history.sqlite3'),allow_expired=True)
            if live else material(context))
        if context['snapshotId']!=('ap-' if live else 'dashboard-')+fingerprint:
            raise RuntimeError('看板快照已变化，请重新提交分析任务')
        from ..cockpit.dashboard_source import filter_stage_selected
        selected,excluded=filter_stage_selected(selected,context['stage'])
        # Registration supplies the schema only. Every task binds its own executor.
        def unbound(params,cwd):
            raise RuntimeError('看板查询只能在绑定快照的任务内执行')
        register_tool(SCHEMA,unbound)
        register_tool(DELIVERY_SCHEMA,unbound)
        register_tool(REPAIR_SCHEMA,unbound)
        session=WebSession(cwd=STATE.cwd,agent_def=STATE.agent_def,
            ontology_store=None,tools_override=[TOOL,DELIVERY_TOOL,REPAIR_TOOL],
            context_header=(
                (('本轮数据来源：页面本次AP取数全部失败，已按同一筛选口径从主库（PostgreSQL）补查，来源已在证据中标为 pg，未混用AP结果。')
                 if (live and context.get('dataSource')=='pg')
                 else (('本轮数据来源：页面本次实时AP响应的冻结结果，另有'+str(len(context.get('fallback',{}).get('metrics') or []))+'项失败指标按同一筛选口径从主库（PostgreSQL）补查，来源已在证据中标为 pg，禁止与AP结果混算。')
                 if (live and context.get('dataSource')=='ap+pg')
                 else ('本轮数据来源：页面本次实时AP响应的冻结结果。' if live else '本轮数据来源：看板交付AP快照。')))
                +'只有看板只读查询工具；不连接默认本体、SQL或其他数据网关。原始请求包含实际筛选，字段标签为口径。缺少同源明细必须披露，禁止另源补数。'),
            tool_executors={TOOL:executor(selected,context['stage'],lean=True)})
        raw_read=session._tool_executors[TOOL]
        read_cache={}
        def read_with_refs(params,cwd):
            from ..reliability import QueryResult, claims_from_query_result
            cache_key=json.dumps(params,ensure_ascii=False,sort_keys=True)
            if cache_key in read_cache:
                return json.dumps(dict(alreadyRead=True,evidenceIds=read_cache[cache_key],instruction='该查询已读取，请引用原证据，不需要重复取数。',data={'rows':[]}),ensure_ascii=False)
            output=raw_read(params,cwd)
            data=json.loads(output)
            claims=claims_from_query_result(QueryResult(data=output),f'{TOOL}-{len(session.query_results)+1}')
            data['evidenceIds']=[claim.id for claim in claims]
            read_cache[cache_key]=data['evidenceIds']
            return json.dumps(data,ensure_ascii=False)
        session._tool_executors[TOOL]=read_with_refs
        session.cockpit_stage_filter=dict(stage=context['stage'],kept=len(selected),excluded=len(excluded),
            fallback=list((context.get('stageEvidence') or {}).get('fallbackMetrics') or []),
            fallbackBlocked=list((context.get('stageEvidence') or {}).get('fallbackBlocked') or []))
        context={**context,'businessDimensions':True}
        install_delivery(session,context)
        from ..cockpit.cards import delivery_summary
        session.validated_delivery_summary = delivery_summary
        session.max_iterations = 2
        session.model_request_limit = 2
        session.model_tools_override = [DELIVERY_TOOL]
        session.allow_interaction = False
        session.require_validated_delivery = True
        session.system_prompt += (
            '\n\n本次为主服务固定卡片任务：服务端已通过正常工具预读证据。'
            '本轮交付形式覆盖通用对话的表格、图表和行动文案要求：'
            '不再查询，不用TableGenerate或ChartGenerate，不输出普通Markdown。'
            '第一轮只调用CockpitDeliverCards，必须包含summary、limitations及各数组。'
            '用户看到的是analysisDimensions业务分析维度，不是待验证假设。分析维度指业务环节（商机、投标、合同、订单、发货等），用真实数字在环节内部展开差异，尽量一风险对应一分析条目；没有已证实机制时causes可为空。'
            '空值和无法评估只放limitations；建议针对已观察的客户、订单或流程问题，纯补指标与修配置不作业务建议。'
            '只有原始AP记录与汇总，不能证明根因，原因status用hypothesis；'
            '建议使用investigation，验收写“形成逐项核查清单并确认结果”等可检查记录。'
            '收到校验问题后，第二轮按拒绝响应指定工具修复；正常草稿局部修补，截断空草稿完整重交；未改字段原样保留。'
            '证据、口径、权限和交付校验始终有效，不得编造根因或改善效果。')
        # Freeze/read evidence deterministically. The model starts with real,
        # normally recorded tool results, not an LLM-generated fetch plan.
        prepared_ids = list(selected)[:18]
        session.initial_read_tools = [dict(type='tool_use', id='cockpit-prepared-'+str(index//6),
            name=TOOL, input={'queryIds':prepared_ids[index:index+6]})
            for index in range(0,len(prepared_ids),6)]
        with STATE.registry_lock:
            STATE.sessions[key]=session
        slot,lease,turn_id,ticket,_=_begin_turn('data',key,cancel_event=cancel,principal_session_id=f"cockpit-id-{context['id']}")
        from ..llm.runtime_config import request_config
        with _turn_execution_scope(session,slot,lease,turn_id,ticket,cancel), request_config(thinking=False, max_tokens=16384, temperature=0.2, reasoning_effort='low'):
            yield session,session.generate_turn(analysis_question({**context,'preparedEvidence':True,'businessDimensions':True})+f'\n本轮已通过工具预读 {len(prepared_ids)} 条查询，证据引用见工具结果。优先直接交付，不重复取数。'+(f'另有 {len(selected)-len(prepared_ids)} 条查询未预读；未读范围必须说明，不得编造或额外读取。' if len(selected)>len(prepared_ids) else ''))
    finally:
        # Release ephemeral in-memory objects only. Never reset/delete chat history.
        with STATE.registry_lock:
            if STATE.sessions.get(key) is session:STATE.sessions.pop(key,None)
            STATE.source_contexts.pop(key,None)


_cockpit_analysis_capacity=threading.BoundedSemaphore(1)

def _cockpit_main_runner(context,cancel,progress):
    from ..cockpit.main_service import run_main_analysis
    from ..cockpit.dashboard_source import stage_gap_result
    if context.get('stageEvidence') and context['stageEvidence'].get('kept')==0:
        progress('本环节缺少匹配的看板指标，未调用模型',[])
        return stage_gap_result(context),[]
    progress('等待Cockpit独立分析配额',[])
    while not _cockpit_analysis_capacity.acquire(timeout=0.2):
        if cancel.is_set():raise InterruptedError('分析已停止')
    try:
        if cancel.is_set():raise InterruptedError('分析已停止')
        return run_main_analysis(context,cancel,progress,_cockpit_main_turn)
    finally:
        _cockpit_analysis_capacity.release()


app.include_router(build_cockpit_router(get_cwd=lambda: STATE.cwd or os.getcwd(),
    main_runner=_cockpit_main_runner,main_context=_cockpit_main_context))


# ---------------------------------------------------------------- 规则引擎
from ..rule_engine.router import build_router as _build_rule_engine_router  # noqa: E402

app.include_router(_build_rule_engine_router())


class RuleEngineChatRequest(BaseModel):
    message: str
    session_id: str
    ontology: str
    rule: Optional[str] = None


def _rule_engine_session(key: str, ontology: str, focus: str):
    """The rule-writing Agent session of ``key``, bound to one ontology."""
    from ..rule_engine import agent as re_agent
    from ..rule_engine import catalog as re_catalog
    with _RULE_ENGINE_LOCK:
        entry = _RULE_ENGINE_SESSIONS.get(key)
        if entry is not None and entry[1].ontology_id == ontology:
            entry[1].focus = focus or entry[1].focus
            _RULE_ENGINE_SESSIONS[key] = _RULE_ENGINE_SESSIONS.pop(key)
            return entry
    agent_def = get_agent_def_registry().get(RULE_ENGINE_AGENT_NAME)
    if agent_def is None:
        raise HTTPException(500, "规则引擎 Agent 未配置：缺少 rule-engine Agent 定义")
    try:
        toolkit = re_agent.Toolkit(ontology, focus)
        header = re_agent.context_header(ontology, focus)
    except re_catalog.CatalogUnavailable as exc:
        raise HTTPException(404, str(exc)) from exc
    session = WebSession(
        cwd=STATE.cwd,
        agent_def=agent_def,
        ontology_store=_source_for_session(key).ontology_store,
        context_header=header,
        tool_executors=re_agent.build_executors(toolkit),
    )
    with _RULE_ENGINE_LOCK:
        _RULE_ENGINE_SESSIONS[key] = (session, toolkit)
        while len(_RULE_ENGINE_SESSIONS) > _RULE_ENGINE_SESSION_CAP:
            _RULE_ENGINE_SESSIONS.pop(next(iter(_RULE_ENGINE_SESSIONS)))
    return session, toolkit


@app.post("/api/rule-engine/chat")
def rule_engine_chat(req: RuleEngineChatRequest):
    """Talk to the rule-writing Agent; the whole ontology is its context."""
    from ..rule_engine import catalog as re_catalog
    message = (req.message or "").strip()
    key = _session_key(req.session_id)
    if not message or not key:
        raise HTTPException(400, "message 和 session_id 不能为空")
    focus = (req.rule or "").strip()
    session, _ = _rule_engine_session(key, req.ontology, focus)
    prompt = message
    if focus:
        prompt = f"[当前规则：{focus} {re_catalog.rule_name(req.ontology, focus)}]\n{message}"
    try:
        slot, lease, turn_id, ticket, cancel = _begin_turn(RULE_ENGINE_MODE, key)
    except HTTPException as exc:
        return _turn_guard_json_response(exc)
    return _run_turn_stream(session, session.generate_turn(prompt, message), slot, lease, turn_id, ticket, cancel)


@app.get("/api/rule-engine/chat/{session_id}/drafts")
def rule_engine_drafts(session_id: str) -> JSONResponse:
    with _RULE_ENGINE_LOCK:
        entry = _RULE_ENGINE_SESSIONS.get(_session_key(session_id))
    return JSONResponse({"drafts": entry[1].drafts.list() if entry else []})


def _rule_engine_html() -> HTMLResponse:
    folder = STATIC_DIR / "rule-engine"
    html = (folder / "index.html").read_text(encoding="utf-8")
    try:
        version = str(int(max(path.stat().st_mtime for path in folder.iterdir() if path.is_file())))
    except (OSError, ValueError):
        version = "1"
    html = (html.replace("@@APP_ROOT_PATH@@", APP_ROOT_PATH)
            .replace("@@RULE_ENGINE_VERSION@@", version)
            .replace("</head>", _account_script() + "</head>", 1))
    return HTMLResponse(html, headers={"Cache-Control": "no-store"})


@app.get("/rule-engine", response_class=HTMLResponse)
@app.get("/rule-engine/", response_class=HTMLResponse)
def rule_engine_page() -> HTMLResponse:
    return _rule_engine_html()


COCKPIT_PAGES = frozenset({"overview", "operations", "analysis"})


def _cockpit_html(page: str) -> HTMLResponse:
    html = (STATIC_DIR / "cockpit" / "index.html").read_text(encoding="utf-8")
    cockpit = STATIC_DIR / "cockpit"
    version_sources = [
        cockpit / "metadata" / "runtime.json",
        cockpit / "cockpit.js",
        cockpit / "assistant.js",
        cockpit / "cockpit.css",
        cockpit / "data-client.js",
        cockpit / "task-progress.js",
        cockpit / "publication-client.js",
        cockpit / "page-client.js",
        cockpit / "insight-components" / "index.js",
        cockpit / "metadata" / "pdt-release-2109836674373566465" / "data-snapshots.json",
    ]
    try:
        asset_version = str(int(max(path.stat().st_mtime for path in version_sources)))
    except OSError:
        asset_version = "1"
    html = (
        html.replace("@@APP_ROOT_PATH@@", APP_ROOT_PATH)
        .replace("@@COCKPIT_PAGE@@", page)
        .replace("@@COCKPIT_VERSION@@", asset_version)
        .replace("</head>", _account_script() + "</head>", 1)
    )
    return HTMLResponse(html, headers={"Cache-Control": "no-store"})


@app.get("/cockpit", response_class=HTMLResponse)
@app.get("/cockpit/", response_class=HTMLResponse)
def cockpit_index(request: Request) -> RedirectResponse:
    query = f"?{request.url.query}" if request.url.query else ""
    return RedirectResponse(url=f"{APP_ROOT_PATH}/cockpit/overview{query}", status_code=307)


@app.get("/cockpit/home", response_class=HTMLResponse)
def cockpit_home(request: Request) -> RedirectResponse:
    query = f"?{request.url.query}" if request.url.query else ""
    return RedirectResponse(url=f"{APP_ROOT_PATH}/cockpit/overview{query}", status_code=307)


@app.get("/cockpit/{page}", response_class=HTMLResponse)
def cockpit_page(page: str) -> HTMLResponse:
    if page not in COCKPIT_PAGES:
        raise HTTPException(404, "驾驶舱页面不存在")
    return _cockpit_html(page)
