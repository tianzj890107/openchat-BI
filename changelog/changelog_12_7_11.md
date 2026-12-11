# eimosp-ontology-agentic-analytics 变更记录（2026-12-07 至 2026-12-11）

> 本文档记录 2026-12-07（周一）至 2026-12-11（周五）当周的最终变更。
> 建立于 2026-12-07，按周直接维护。

## 维护规则

- 当周变更直接写入本文档。
- 相关修改合并为一条记录，记录截至当周的最终行为。

## 智能分析对话与本体命中

- 2026-12-07，AgentKit 工作台和储小测智能助手在每轮使用一个活动框承载「分析 SOP」「命中本体」「工具调用」。滚入展开的长列表时三项标题一起吸顶，SOP 折叠时仍显示当前步骤和可用的执行说明。命中按钮按会话去重计数，点击直接打开带类型筛选的关系图。会话图只呈现实际命中的节点，标明直接关系、根据间接路径或平台邻域推导的关联，以及同次检索命中。点击节点可进入锚点子图并关系扩散，返回后保留筛选。主要涉及 `frontend/agentkit` 的对话及关系图组件、`frontend/src/ontologyHitsGraphModel.js`、两套静态资源与工作台规格。

## 本体库与数据源下拉菜单

- 2026-12-08，AgentKit 工作台「切换本体库/数据源」中的本体库、业务数据源、检索模式和本地图库统一为工作台下拉组件。菜单适配深浅主题和窄屏，支持列表滚动与键盘操作，勾选当前项。缺少绑定的数据源仍标记为不可用，本地和远程选项继续在同一列表内显示，保留配对联动及保存流程。涉及 `frontend/agentkit/components/Settings.jsx`、`agentkit-theme.css` 和两套静态资源。

## 储小策独立助手与会话组件

- 2026-12-11，Cockpit 助手入口跳转到可分享的 `/cockpit/assistant`，返回主页后左侧显示会话栏。会话栏通过 `/cockpit/assistant/sessions` 对外提供 iframe 嵌入，顶部直接显示「新建会话」，随后是搜索框和历史列表，支持选取历史和归档。独立页同时显示对话和看板，输入框随对话区贴底。移除助手底部视图与只读数据源导航，以及顶部「显示对话看板」「收起」。涉及独立页路由、`frontend/agentkit`、Cockpit 宿主和助手规格。
- 2026-12-11，Cockpit 的会话栏和 360 助手共用独立 PostgreSQL 主表，按登录租户与用户隔离。保留回看快照以及服务端消息、证据和待澄清状态，可在重启后续聊。旧记录按明确的归属映射沿用原会话 ID，旧快照可回看。WorkBench 会话继续走自己的存储链路。涉及 `bi_agent/web/cockpit_sessions.py`、360 会话接口及助手传输适配。

## 附件与分析口径恢复

- 2026-12-09，配置会话 PG 后，新上传将附件原件与解析结果保存到 `bi_agent_reports`，使用原附件 ID 恢复正文和表格。旧上传卷继续兼容，历史激活时可按旧 ID 补存完整附件。缺附件时的普通追问保留历史附件关联，恢复上传卷后可继续打开。分析工作台保存和恢复指标、期间、范围、维度、筛选及比较口径。原工具记录中的证据仍随会话快照保存。涉及 `bi_agent/report/store.py`、`bi_agent/web/report_pg.py`、工作台会话保存和恢复接口。

## 会话历史 PostgreSQL 镜像改为代码内置（pdt 免环境变量）

- 2026-12-07，`bi_agent/web/conversation_pg.py` 新增内置镜像目标（`172.16.5.181:32444/ywln_gov`、`public.bi_agent_conversations`），pdt 这类无法改运行环境变量的部署无需再设置 `CONVERSATION_STORE` / `CONVERSATION_PG_*` 即可写入会话历史。
- 2026-12-07，数据库调整后会话镜像表移到 `public` schema：内置默认值与 `_from_environment` 都不再继承 `PROCESS360_PG_SCHEMA` / `WORKBENCH_PG_SCHEMA`（这两个仍指向 `ded_public`、`ywln_crm` 的业务数据），避免镜像写到已经没有该表的 schema；`.env.example` 同步标注。真实库 `public` 与 `ded_public` 两侧行数一致（11 行），切换后写入/回读验证通过。
- 内置目标只在运行时指向 `pdt-dev` 时自动启用；其它环境仍保持关闭，避免把客户环境的会话写进共享内网库。环境变量依旧优先，`CONVERSATION_STORE=off` 可整体关闭镜像。
- 新增失败熔断：镜像不可达时记录一次失败并在 300 秒内跳过重试，避免每次保存会话都等连接超时。
- 新增 `GET /api/conversations/mirror` 只读状态接口，返回目标库、最近一次结果与实际行数（不含口令），部署后无需登录服务器即可确认是否真的写入。
- 验证：`tests/test_conversation_pg_mirror.py` 15 项通过（含 schema 不继承业务库、内置目标使用 `public` 两条）；容器内加载 app 后接口返回 `enabled=true`；在真实库 `public.bi_agent_conversations` 上完成 upsert→回读→清理的写入验证，行数回到 11。

## 命中本体关系图弹窗放大与图标化操作

- 2026-12-07，命中本体的关系图弹窗尺寸放大：面板宽度上限 880px → 1280px，高度 540px 固定值 → 84dvh（随视口自适应），画布区最小高度 360px → 520px，窄屏仍按容器百分比收敛不溢出。
- 「重置视图」「关闭」两个文字按钮改为图标按钮：重置用刷新图标、关闭用叉号图标，均为 30×30 方形点击区；保留 `aria-label` 与 `title`（重置视图 / 关闭），键盘与读屏可用，焦点循环逻辑不变。
- 子图视图（点选命中本体后进入的那层）同步改为图标按钮，两处保持一致的交互。
- 涉及 `frontend/agentkit/components/OntologyHitsGraph.jsx`、`OntologyGraph.jsx`、`agentkit-theme.css`；重编 `workbench-agentkit.*` 与 `workbench-assistant.*` 两套静态资源。
- 测试：`tests/workbench_agentkit_dom.test.mjs` 新增断言（两个按钮可按可访问名定位、无可见文字、含 SVG 图标），17 项通过。

## 会话列表归档

- 2026-12-07，智能分析和储小策智能助手的会话列表增加悬浮归档图标和二次确认。成功后从活跃列表移除，失败可重试。归档保留原会话和分析结果，在本地快照和已启用的 PostgreSQL 镜像上记录 `archived_at`，重启后仍保持归档。移除用户侧的会话删除、彻底删除和清空回收站接口。涉及 `frontend/agentkit`、`bi_agent/web/conversations.py`、`bi_agent/web/conversation_pg.py` 及两套会话入口。

## 单本体子图恢复旧版配色与布局

- 2026-12-07，AgentKit 的锚点子图恢复旧版配色及关系聚类、语义环形两种布局。大量末端属性默认收起，可按需展开，锚点、选中本体及桥接属性继续显示。展开属性与切换布局复用当前数据，关系扩散仍调用原子图接口。涉及 `OntologyGraph.jsx`、`ontologyGraphModel.js` 和两套 AgentKit 静态资源。

## 工具调用标题行、指标取数与平台调用诊断

- 2026-12-07，工具调用行标题保留「工具名 + 一行简介」，移除「已完成 · Nms」和「第 N 次执行」；指标简介优先显示中文名，不显示 `B01/B02` 编码。
- 2026-12-07，SOP 展开内容显示在自己的标题下方。连续相关调用共用一段阶段计划，公开说明随结构化快照保存，阶段缺少模型说明时显示其业务用途。工具摘要使用本体名称、表结构与可用字段数、表格标题和行数或图表标题及类型。原始参数与数据仍在详情中。涉及 `bi_agent/runtime/session.py`、`frontend/agentkit` 对话及工具摘要组件。
- `MetricCalculation` 支持编码优先（`B02` 先按 `Indicator WHERE code` 命中），命中后直接调用平台 `analysis/data/query` 取数并在定义后附取数结果/错误，不再只返回指标定义。
- 修复图子图回退的 `paramsList`：`[["code", ...]]` / `[["codes", ...]]` 改为命名参数 `[{"code": ...}]` / `[{"codes": ...}]`，与平台 ArcadeDB 的命名绑定一致；此前会把整个列表当成一个位置参数，导致 `HTTP 500 Found 1 arguments`。
- `RemoteOntologyClient` 记录最近 30 次失败的平台 HTTP 调用（方法、路径、仓库、状态、`X-Request-Id`、响应体），新增只读 `GET /api/ontology/last-errors`，便于与平台日志对照；同时写入应用 warning 日志。
- 验证：指标编码解析、平台错误 request-id 记录、工具简介与 DOM 测试通过。

## 卡片读取兼容 PDT 前端入参

- 2026-12-10，`POST /api/cockpit/ai-components/query` 兼容 PDT 页面的实际入参：`viewpoint.value` 传组织 ID 时回退到 `viewpoint.label`（仅当 value 为纯数字且 label 非空）；`filters` 为空时，若该卡片+视角下只有一个已发布筛选集则自动复用，存在多个或没有筛选集时仍返回 404。涉及 `bi_agent/cockpit/component_results.py` 与 `tests/test_cockpit_component_results.py`。

## 卡片读取接口：统一业务码

- 2026-12-10，`POST /api/cockpit/ai-components/query` 统一业务码：成功 `0`；无结果 `10003`（HTTP 200，空态而非故障）；
  参数错误 `10001`（422）；数据集未启用 `10005`、存储不可用 `10006`（503）；无权限 `10002`（403，预留）。
  路由不存在仍是框架 `404 {"detail":"Not Found"}`，与业务码区分。同步 `API/cockpit-component-results.md`、夹具与测试。

## 原型夹具生成器与原型数据落库

- 2026-12-10，原型夹具生成和 PDT 数据恢复的最终状态见 [本周驾驶舱联调记录](changelog_12_7_12_11.md)。

## 卡片读取：接受页面 alias 与 time 维度码

- 2026-12-10，PDT 页面在 filters 里带 `alias` 且年度维度编码为 `time`，此前触发 422（`alias` Extra inputs are not permitted）。
  `ComponentFilter` 改为忽略未知展示字段，`identifierCode` 的 `time` 归一化为 `YWLN_D044` 后再算 scope，
  页面请求与已发布数据命中同一行；补纯函数用例。

## 卡片读取：成功业务码保持 200

- 2026-12-10，PDT 前端按 `code===200` 判定成功；统一业务码时把成功码改成 0 导致页面一直 pending、最后无内容。
  成功码恢复为 200，错误码保持 10001/10002/10003/10005/10006 不变，同步文档与测试。

## 卡片读取：客户交付无需环境变量即可使用内置 PostgreSQL

- 2026-12-10，`conversation_pg` 新增 `builtin_config()`，`/api/cockpit/ai-components/query` 在
  `config()` 为 `None`（客户交付没有 `pdt-dev` 标记 URL）时回退到内置
  `172.16.5.181:32444/ywln_gov/public`，恢复卡片结果读取，不需要改启动环境；
  会话镜像仍按原标记逻辑，显式 `CONVERSATION_STORE=off` 依旧关闭。

## 亿纬锂能 POC 资料收拢到 POC阶段

- 2026-12-11，`docs/亿纬锂能/` 下的 POC 过程资料（本体工作簿、需求交互稿、查询与导出文件）统一移入
  `docs/亿纬锂能/POC阶段/`；同步更新 4 处运行引用：`bi_agent/cockpit/assets/opportunity-v2|v3|sales-shipment/config.json`
  与 `bi_agent/analysis360/assets/global-ontology.json` 的本体文件路径，功能不受影响。
