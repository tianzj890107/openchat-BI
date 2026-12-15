# 公司权限接入核对清单

2026-12-14 · 供应用负责人、网关和 IAM 团队确认。下文区分当前实现和待确认设计。此清单不代表路由已注册或权限已经生效。

## 当前实施范围

2026-12-14 更新 · 本轮只接入 [MAL 用户账号透传](../provided/mal-user-account.md)。登录、登出和用户管理由宿主负责。下文的完整 SSO 和全量功能点是平台核对项，暂不纳入 Agent 开发范围。Analytics 已按账号区分活动会话、请求内本体缓存和 AP 请求复用。Workbench 历史持久化未迁移。Cockpit 个人会话仍使用原有租户和用户校验。独立夜间作业 `scripts.publish_cockpit_components --publish` 在发布期间使用账号 `395`，不影响交互请求、预览和全天轮询。

## 需要平台确认的配置

| 项目 | Ontology Agent | Analytics |
| --- | --- | --- |
| 现有业务前缀 | `/api/ontology-agent`，建模工作台在 `/modeling` 下 | `/api/ontology-agentic-analytics`，以实际挂载配置为准 |
| 登录应用 | 确认环境域名、应用挂载路径、X-App-Id、appCode | 确认 Workbench、Cockpit 和嵌入入口是否同一应用 |
| 注册结果 | 核对下表的登录和权限接口，以及建模、映射、维度、转译、MCP 路由 | 核对下表和 [Analytics 路由表](analytics-routes.md)，区分页面、业务、内部和运维 |
| 服务端授权 | 提供可信用户和租户来源、API 授权契约、平台任务的服务身份和委托规则 | 提供相同契约，补充查询维度、数据源及发布结果的授权范围 |

现有 ONTOLOGY_APP_ID、X360_APP_ID 等用于访问上游。登录应用 ID、功能点所属 appCode、接口 apiCode 是三项不同配置。注册时需提供各应用实际值，确认网关是否转发 Cookie、如何清除客户端自带的身份头、代理到服务时如何证明用户身份。只需要脱敏样例，不在仓库保存 Cookie、令牌和密钥。

## 登录和功能权限

以 [SSO 行为契约](../received/iam/eimos-gateway-sso/reference/contract.md) 和 [权限开发配置指南](../received/iam/权限开发配置指南.md) 第 2.1、4.1–4.3 节为准。以下路径均相对环境的 `/api/gateway2/`。网关 XHR 和 fetch 带应用的 X-App-Id 和 Cookie。

| 方法 | servicePath | 判断与处理 |
| --- | --- | --- |
| GET | `gw-bff/api/auth/login` | 浏览器整页跳转，redirect 为当前站点、挂载路径、页面、查询串和片段组成的绝对 URL |
| POST | `gw-bff/api/auth/logout` | 清理本地状态，给 logoutUrl 内的 post_logout_redirect_uri 写入绝对 continue，失败时回登录入口 |
| GET | `iam/sysAndUser/info` | 核对 userId、userAccount、tenantId 实际层级。401 重新登录，4003/403003 显示未注册，业务码 500 保持会话但禁止用旧身份读取私有记录 |
| GET | `iam/v3/auth/app/user/function-points/{appCode}` | 当前应用内精确匹配 data.fds，data.isAdmin 严格为 true 时跳过该应用功能点筛选。无权页面不发业务请求 |
| POST | `iam/user/v2/page2` | 仅需要用户选择器的页面申请 |

前端页面和按钮依赖功能点。后端还要验证具体操作与数据范围。指南描述的 Java 授权查询接受 appCode、apiCode 和 userAccount，未给 Python 可调用的传输契约。需确认 URL、方法、服务认证、租户传递、未控权和失败的区分、hasApiAuth 以及数据维度响应示例。超时、异常、认证信息不全不能解释为未控权。业务查询若依赖下游执行授权，需确认下游确实按当前用户过滤。预计算快照、文件、SQL 直连和缓存命中也要检查授权。

## Ontology Agent 入口核对

以 `packages/ontology-agent-entry`、`open-claude/oc_codex_server.py`、`open-claude/open_claude/agent_proxy.py` 及各子服务为准。代理先于工作台用户检查处理请求，统一入口和子服务的可达路径需要一起核对。

| 入口 | 当前行为或接口 | 应分别确认的权限 |
| --- | --- | --- |
| 建模工作台 | `/modeling`、`/mission`、`/merge`、`/api/mission/task` | 页面访问、平台任务上下文、本体库范围、整合与消歧 |
| 项目与任务 | `/api/projects`、`/api/tasks`、详情、events、send、approve、auto-approve、platform-status | 查看、创建、执行、审批、自动审批、回写。SSE 与详情检查同一归属 |
| 工作区 | `/api/files`、`/api/download`、`/p/*`、`/api/upload`、`/api/minio/upload` | 项目、任务和文件归属，区分上传、预览和下载 |
| 配置 | `/api/meta`、`/api/model`、`/api/params`、`/api/apikey`、`/api/admin/apikey` | 用户配置与管理员配置分开 |
| 语义映射和维度 | `/mapping`、table-selection、binding-recommendations、rule-generation、runs 下的 events 与 trace | 平台服务身份、本体库和执行 ID 绑定，回调单独校验目标与授权 |
| 内部作业 | `/internal/mapping-agent/v1/jobs`、状态和取消 | 服务间调用，限制网关暴露范围 |
| 表达式转译 | `/expression/api/nl2expression`、`/expression/api/expression2nl` 及短路径 | X360 调用身份和可用资源范围 |
| 工具 | `/mcp/modeling`、`/mcp/eam-da` | 代理对两类 MCP 未要求服务令牌，需确定工具调用方、授权范围和健康探针例外 |

兼容前缀、独立进程和子服务直连应核对部署可达性。历史独立建模入口和统一镜像分开登记，避免重新启用退役服务。代理与映射服务存在未配置令牌时放行的分支，需与调用方确定切换策略。

## Analytics 与会话归属

| 范围 | 当前实现 | 待确认的最小改动 |
| --- | --- | --- |
| Workbench | `bi_agent/web/app.py` 的运行态以 session_id 为主，空值可落到共享状态。文件索引按目录组织，PG 镜像主键为 kind、id | 从已验证身份构造所有者，覆盖活动会话、锁、来源、角色、索引、快照、镜像、归档、恢复及同步。拒绝跨用户覆盖同名记录 |
| Cockpit 助手 | `bi_agent/web/cockpit_sessions.py` 现有 PG 主键为 tenant_id、user_id、session_id，身份由网关共享凭据和身份头验证 | 保留表和现有入口关系。确认旧身份头与 IAM 的用户 ID 对应后再切换。覆盖独立页、嵌入、历史、续聊、澄清和本体子图 |
| 深度分析与附件 | 交接通过 handoff_id 获取上下文，报告 PG 表以 id 为主键 | 交接创建、读取与消费都核对所有者。附件、预览、图表和下载逐项检查，不能只过滤历史列表 |
| Cockpit 业务数据 | 卡片、页面、查询、快照、证据、任务及发布结果有独立入口 | 总裁和产品部视角由服务端授权限制，缓存按授权范围复用，刷新、预热、派发分开授权 |
| 规则与系统配置 | 规则查看、测试、编辑、还原、导入、诊断和数据源配置 | 单列读、执行、写入和运维操作，覆盖旧页面和备用入口 |
| MCP 和流程任务 | 多个 RPC 操作复用 HTTP 入口，部分接口依赖可选 Bearer 令牌 | 区分机器调用与用户委托，分别校验工具、产物、租户、任务及写操作 |

建议使用已验证的租户与稳定用户 ID 作为个人会话边界。userAccount 用于平台授权查询。个人历史默认仅本人可见。既有无归属内容保持原状，未经确认不迁移、不分配到首次登录账号。账号切换时重新加载身份和权限，旧页面缓存、会话指针和未结束请求不能进入新账号。

## 联调验收

1. 按 [SSO 验收表](../received/iam/eimos-gateway-sso/reference/acceptance.md) 核对登录回跳、刷新、登出、401、未注册和资料降级。
2. 使用同租户两用户及另一租户同名用户，刻意使用相同 session_id。在隔离测试数据上验证互不可见、不可续写、不可覆盖，重启后本人可恢复。核对管理员是否遵循确认后的个人历史策略。
3. 逐项验证详情、事件流、交接、附件、图表、规则导入和服务入口。撤销授权后重新请求，确认不会透过旧缓存继续读取。无身份、错应用和 IAM 调用失败时不得执行受保护操作。
4. 两个业务范围不同的账号查询同一张卡片，对照明细、汇总、导出和缓存结果。使用空授权范围验证拒绝或空数据。单独检查后台任务不会借用个人会话身份。
