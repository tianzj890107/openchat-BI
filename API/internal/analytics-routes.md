# Analytics 路由核对表

按 2026-12-14 的代码列出 138 条路由声明，含按配置启用的接口。路径为应用内部路径，文件相对 `bi_agent/`。分组只用于核对业务范围。平台尚需确认实际注册的 servicePath、apiCode、功能点和数据范围。

FastAPI 的自动文档、OpenAPI、静态挂载、网关别名及 MCP 内部工具需要另行核对，未计入装饰器清单。变更路由时同步检查应用前缀和嵌套路由，避免把一个组的所有请求统一放行。

## 分析、澄清、任务与图表（8）

| 方法 | 应用路径 | 源文件 |
| --- | --- | --- |
| POST | `/api/chat` | `web/app.py` |
| POST | `/api/choice` | `web/app.py` |
| POST | `/api/experimental/langgraph/chat` | `web/app.py` |
| POST | `/api/experimental/langgraph/choice` | `web/app.py` |
| GET | `/api/meta` | `web/app.py` |
| POST | `/api/session/reset` | `web/app.py` |
| POST | `/api/task-alert/manual-create` | `web/app.py` |
| GET | `/charts/{filename:path}` | `web/app.py` |

## 本体检索与诊断（5）

| 方法 | 应用路径 | 源文件 |
| --- | --- | --- |
| GET | `/api/ontology/all` | `web/app.py` |
| GET | `/api/ontology/element-types` | `web/app.py` |
| GET | `/api/ontology/last-errors` | `web/app.py` |
| GET | `/api/ontology/seen` | `web/app.py` |
| POST | `/api/ontology/subgraph` | `web/app.py` |

## 页面与兼容入口（10）

| 方法 | 应用路径 | 源文件 |
| --- | --- | --- |
| GET | `/` | `web/app.py` |
| GET | `/asset_overdue_inventory.html` | `web/app.py` |
| GET | `/ceo_cockpit.html` | `web/app.py` |
| GET | `/ceo_dashboard.html` | `web/app.py` |
| GET | `/ceo_dashboard_standalone.html` | `web/app.py` |
| GET | `/dashboard.html` | `web/app.py` |
| GET | `/new_analysis_nav_chat_board.html` | `web/app.py` |
| GET | `/workbench` | `web/app.py` |
| GET | `/workbench-agentkit` | `web/app.py` |
| GET | `/workbench-legacy` | `web/app.py` |

## 健康检查（3）

| 方法 | 应用路径 | 源文件 |
| --- | --- | --- |
| GET | `/api/mcp/health` | `web/mcp_endpoint.py` |
| GET | `/health` | `web/app.py` |
| GET | `/healthz` | `web/app.py` |

## Cockpit 助手与深度分析交接（11）

| 方法 | 应用路径 | 源文件 |
| --- | --- | --- |
| POST | `/api/analysis360/chat` | `web/app.py` |
| POST | `/api/analysis360/choice` | `web/app.py` |
| POST | `/api/analysis360/handoff` | `web/app.py` |
| GET | `/api/analysis360/handoff/{handoff_id}` | `web/app.py` |
| GET | `/api/analysis360/history` | `web/app.py` |
| POST | `/api/analysis360/history` | `web/app.py` |
| GET | `/api/analysis360/history/{session_id}` | `web/app.py` |
| POST | `/api/analysis360/history/{session_id}/archive` | `web/app.py` |
| POST | `/api/analysis360/ontology/subgraph` | `web/app.py` |
| GET | `/cockpit/assistant` | `web/app.py` |
| GET | `/cockpit/assistant/sessions` | `web/app.py` |

## 配置、数据源与偏好（8）

| 方法 | 应用路径 | 源文件 |
| --- | --- | --- |
| GET | `/api/config` | `web/app.py` |
| PUT | `/api/config` | `web/app.py` |
| POST | `/api/graph/build` | `web/app.py` |
| GET | `/api/roles` | `web/app.py` |
| PUT | `/api/roles` | `web/app.py` |
| GET | `/api/sources` | `web/app.py` |
| PUT | `/api/sources` | `web/app.py` |
| GET | `/api/system-prompt` | `web/app.py` |

## Workbench 会话与归档（11）

| 方法 | 应用路径 | 源文件 |
| --- | --- | --- |
| GET | `/api/conversations` | `web/app.py` |
| GET | `/api/conversations/mirror` | `web/app.py` |
| POST | `/api/conversations/restore` | `web/app.py` |
| POST | `/api/conversations/save` | `web/app.py` |
| GET | `/api/conversations/trash` | `web/app.py` |
| POST | `/api/conversations/trash/{cid}/restore` | `web/app.py` |
| POST | `/api/conversations/{cid}/activate` | `web/app.py` |
| POST | `/api/conversations/{cid}/archive` | `web/app.py` |
| GET | `/api/conversations/{cid}/assets` | `web/app.py` |
| GET | `/api/conversations/{cid}/preview` | `web/app.py` |
| GET | `/api/conversations/{cid}/record` | `web/app.py` |

## 报告与附件（12）

| 方法 | 应用路径 | 源文件 |
| --- | --- | --- |
| POST | `/api/report/activate` | `web/app.py` |
| PUT | `/api/report/attachments` | `web/app.py` |
| POST | `/api/report/chat` | `web/app.py` |
| POST | `/api/report/choice` | `web/app.py` |
| POST | `/api/report/compose` | `web/app.py` |
| PUT | `/api/report/config` | `web/app.py` |
| POST | `/api/report/generate` | `web/app.py` |
| GET | `/api/report/list` | `web/app.py` |
| POST | `/api/report/session/reset` | `web/app.py` |
| GET | `/api/report/status` | `web/app.py` |
| POST | `/api/report/upload` | `web/app.py` |
| DELETE | `/api/report/{rid}` | `web/app.py` |

## 规则引擎（15）

| 方法 | 应用路径 | 源文件 |
| --- | --- | --- |
| POST | `/api/rule-engine/chat` | `web/app.py` |
| GET | `/api/rule-engine/chat/{session_id}/drafts` | `web/app.py` |
| POST | `/api/rule-engine/check` | `rule_engine/router.py` |
| GET | `/api/rule-engine/contract` | `rule_engine/router.py` |
| GET | `/api/rule-engine/ontologies` | `rule_engine/router.py` |
| POST | `/api/rule-engine/ontologies/{ontology_id}/import` | `rule_engine/router.py` |
| GET | `/api/rule-engine/ontologies/{ontology_id}/rules` | `rule_engine/router.py` |
| GET | `/api/rule-engine/ontologies/{ontology_id}/rules/{code}` | `rule_engine/router.py` |
| POST | `/api/rule-engine/ontologies/{ontology_id}/rules/{code}` | `rule_engine/router.py` |
| GET | `/api/rule-engine/ontologies/{ontology_id}/rules/{code}/history` | `rule_engine/router.py` |
| POST | `/api/rule-engine/ontologies/{ontology_id}/rules/{code}/restore-builtin` | `rule_engine/router.py` |
| POST | `/api/rule-engine/ontologies/{ontology_id}/rules/{code}/test` | `rule_engine/router.py` |
| GET | `/api/rule-engine/ontologies/{ontology_id}/template.xlsx` | `rule_engine/router.py` |
| GET | `/rule-engine` | `web/app.py` |
| GET | `/rule-engine/` | `web/app.py` |

## Cockpit 页面、发布结果与查询（21）

| 方法 | 应用路径 | 源文件 |
| --- | --- | --- |
| POST | `/api/cockpit/ai-components/query` | `cockpit/component_results.py` |
| GET | `/api/cockpit/ai-publications` | `cockpit/router.py` |
| POST | `/api/cockpit/ai-tables/{table_key}/query` | `cockpit/router.py` |
| GET | `/api/cockpit/bootstrap` | `cockpit/router.py` |
| GET | `/api/cockpit/data/config` | `cockpit/router.py` |
| POST | `/api/cockpit/data/query` | `cockpit/router.py` |
| GET | `/api/cockpit/engines` | `cockpit/router.py` |
| GET | `/api/cockpit/evidence` | `cockpit/router.py` |
| GET | `/api/cockpit/metadata` | `cockpit/router.py` |
| GET | `/api/cockpit/page` | `cockpit/router.py` |
| POST | `/api/cockpit/page` | `cockpit/router.py` |
| POST | `/api/cockpit/page/lookup` | `cockpit/router.py` |
| GET | `/api/cockpit/publications/cards` | `cockpit/router.py` |
| GET | `/api/cockpit/publications/period-coverage` | `cockpit/router.py` |
| GET | `/api/cockpit/publications/status` | `cockpit/router.py` |
| GET | `/api/cockpit/snapshot` | `cockpit/router.py` |
| GET | `/api/cockpit/startup` | `cockpit/router.py` |
| GET | `/cockpit` | `web/app.py` |
| GET | `/cockpit/` | `web/app.py` |
| GET | `/cockpit/home` | `web/app.py` |
| GET | `/cockpit/{page}` | `web/app.py` |

## MCP、流程任务与产物（16）

| 方法 | 应用路径 | 源文件 |
| --- | --- | --- |
| DELETE | `/api/mcp` | `web/mcp_endpoint.py` |
| GET | `/api/mcp` | `web/mcp_endpoint.py` |
| POST | `/api/mcp` | `web/mcp_endpoint.py` |
| GET | `/api/mcp/artifacts/{filename}` | `web/mcp_endpoint.py` |
| DELETE | `/api/mcp/general` | `web/mcp_endpoint.py` |
| GET | `/api/mcp/general` | `web/mcp_endpoint.py` |
| POST | `/api/mcp/general` | `web/mcp_endpoint.py` |
| DELETE | `/api/mcp/process360` | `web/mcp_endpoint.py` |
| GET | `/api/mcp/process360` | `web/mcp_endpoint.py` |
| POST | `/api/mcp/process360` | `web/mcp_endpoint.py` |
| DELETE | `/api/mcp/tasks` | `web/mcp_endpoint.py` |
| GET | `/api/mcp/tasks` | `web/mcp_endpoint.py` |
| POST | `/api/mcp/tasks` | `web/mcp_endpoint.py` |
| GET | `/api/process360/requests/{request_id}` | `web/mcp_endpoint.py` |
| GET | `/api/process360/task-orders` | `web/mcp_endpoint.py` |
| POST | `/api/process360/task-orders` | `web/mcp_endpoint.py` |

## Cockpit 预热、刷新与诊断（7）

| 方法 | 应用路径 | 源文件 |
| --- | --- | --- |
| POST | `/api/cockpit/analyses/refresh` | `cockpit/router.py` |
| POST | `/api/cockpit/combined/preheat` | `cockpit/router.py` |
| GET | `/api/cockpit/diagnostics` | `cockpit/router.py` |
| POST | `/api/cockpit/model/probe` | `cockpit/router.py` |
| POST | `/api/cockpit/publications/refresh` | `cockpit/router.py` |
| POST | `/api/cockpit/quotation/preheat` | `cockpit/router.py` |
| POST | `/api/cockpit/stages/{stage}/preheat` | `cockpit/router.py` |

## Cockpit 分析与任务（11）

| 方法 | 应用路径 | 源文件 |
| --- | --- | --- |
| GET | `/api/cockpit/analyses` | `cockpit/router.py` |
| POST | `/api/cockpit/analyses` | `cockpit/router.py` |
| GET | `/api/cockpit/analyses/published` | `cockpit/router.py` |
| GET | `/api/cockpit/analyses/{aid}` | `cockpit/router.py` |
| POST | `/api/cockpit/analyses/{aid}/cancel` | `cockpit/router.py` |
| POST | `/api/cockpit/analyses/{aid}/draft` | `cockpit/router.py` |
| GET | `/api/cockpit/analyses/{aid}/report` | `cockpit/router.py` |
| GET | `/api/cockpit/tasks` | `cockpit/router.py` |
| GET | `/api/cockpit/tasks/{tid}` | `cockpit/router.py` |
| POST | `/api/cockpit/tasks/{tid}` | `cockpit/router.py` |
| POST | `/api/cockpit/tasks/{tid}/dispatch` | `cockpit/router.py` |
