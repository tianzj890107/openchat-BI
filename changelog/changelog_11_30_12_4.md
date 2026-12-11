# 20261130–20261204 变更记录（本周）

> 本文档记录 2026-11-30（周一）至 2026-12-04（周五）的变更。
> 按“周末内容并入下一周”规则，2026-11-28（周六）完成的架构图更新记入本文件，并标注实际日期。

## 本周变更

### 2026-11-28 智能分析 Agent 架构图更新到当前工作区

- 重画 `docs/diagrams/archify/analytics-agent-architecture.architecture.json/html` 与
  `docs/diagrams/12-analytics-agent-architecture.md`：六层、二十六个能力块。
- 新增当前入口与判断能力：经营看板/场景卡片、嵌入式助手/AgentKit 工作台、场景规则与风险判定；
  “权限与可见范围”扩写为场景/角色/行/字段/期间，“事实取数”补期间与快照语义。
- 版本口径：当前工作区 2026-11-28；正式版本仍为 `ontology-v0.1.14`。只画当前能力，
  历史版本见 `docs/versions/`。
- 图形由 Archify 生成：`validate` 9/9、0 error/0 warning，`visual-check` 四个视口均通过；
  生成后已执行 `apply_default_theme.py` 固定浅色。
- 同步更新 `docs/diagrams/README.md` 图目录、当前版本基线与能力块数量。
- 本次只改文档与图形，未修改产品代码、接口、依赖或部署；未 push、未创建 MR/tag/Release、未部署。

### 2026-12-03 本体元素类型动态发现与 pdt 风险库核对

- `RemoteOntologyClient` 新增 `list_meta_elements`：读取 `GET /manual/modeling/meta-elements?enabled=true`，
  返回元素的 `code/name/label/graphObjectType/pgTableName`，按 `ONTOLOGY_CACHE_TTL_SECONDS` 缓存。
- 语义检索的候选类型改为“静态清单 + 平台动态类型”：优先使用 `graphObjectType`，去重并过滤合法标识符；
  平台接口 401/不可用或 `ONTOLOGY_DYNAMIC_TYPES=0` 时自动回退原静态清单（旧网关行为不变）。
  平台新增 Risk/Anomaly 等类型后无需改代码即可进入检索。
- 新增只读接口 `GET /api/ontology/element-types`：返回当前平台类型目录（本地模式 400，平台异常 502），
  用于各环境核验实际可读类型。
- pdt 实测（2026-12-03）：仓库目录可读到 9 个本体库，包含新增的「商机预测缺口风险本体库」(25,
  `opportunity_risk`) 和「商机预测风险本体库_dcc」(26, `opportunity_risk_dcc`)；类型目录接口需要平台
  访问 token，应用侧凭据下需部署后用 `/api/ontology/element-types` 输出实际类型。
- 主要文件：`bi_agent/ontology/remote.py`、`bi_agent/tools/remote_ontology_tools.py`、
  `bi_agent/web/app.py`、`tests/test_remote_dynamic_types.py`。
- 验证：动态发现（缓存、合并、新类型进入检索、401 回退、开关）与相关后端 63 项通过；Node 153 项通过。

### 2026-12-03 通用智能分析接入 360 风险 SOP

- 通用分析 Agent（`.claude/agents/bi-analyst.md`）与技能 SOP（`ontology-analytics-skill/references/01-sop.md`）
  新增「风险问句的专用路径」：Risk/Issue/Goal 定位 → 关联指标/规则/阈值/窗口 → MetricQuery 取证据
  （FactQuery 仅作回退）→ 原因因子/问题根因与证据编号 → 风险条目与建议；平台缺风险元素时明确本体缺口，
  无证据不排序、不结论。
- `analysis_policy` 新增 `wants_risk` 与 `RISK_ANALYSIS_REQUEST` 路由：风险问句要求 ontology 语义查询
  优先、数据和证据必填；无可用工具时走能力受限而不是编造答案。
- pdt 元素类型实测 16 个：新增 `risk`、`issue`、`action`、`goal`，以及 `physical_table`、`field`、`status`、
  `demension_derived_rule`（平台拼写）；`business_rule` 的 `graphObjectType` 为 `BusinessRule`。
- 验证：新增风险策略 5 项；策略/路由回归 250 项通过。

### 2026-12-03 合并 master：保留 AgentKit 分析工作台并叠加储小策助手

- 将 `gitlab/master` 合入 `feature/chuxiaoce-agentkit-ui`，解决 12 个冲突：AgentKit 源码以 master 的
  分析工作台修复为基础，叠加储小策助手模式（宿主握手、只读 Composer、360 证据表格、assistant fetch）；
  `app.py` 保留 master 的 `/workbench-agentkit`、legacy、报表接口，同时补回 360 交接/聊天/澄清、
  360 历史与元素类型接口；`remote.py` 保留 master 的路由发现并补回平台类型目录；会话恢复 G360 SOP 映射。
- 前端拆成两个独立构建：`workbench-agentkit.js/css` 供 `/workbench-agentkit` 分析页，
  `workbench-assistant.js/css` 供 `/workbench?a360=assistant` 储小策页，互不覆盖。
- 验证：Node 223 项、合并后相关 Python 79 项通过；MR !56 冲突已清零。

### 2026-12-03 报表上传支持 Markdown（.md / .markdown）

- `bi_agent/report/parser.py`：新增 Markdown 解析，按 UTF-8 读取为一个文本块，保留标题、表格和列表；
  `SUPPORTED_EXT`/`parser_availability` 增加 markdown。
- `bi_agent/report/store.py`、`/api/report/upload`、`ReportControls` 的文件选择器同步放行 `.md`/`.markdown`，
  错误提示更新为 PDF / Word / Markdown。
- 测试：新增 Markdown 解析与 `ReportStore` 保存/列表 2 项；上传、解析和报表路径不变。

### 2026-12-03 pdt Kaniko 构建修复：pip 走国内镜像并加重试

- 现象：pdt-dev 构建 `20261203162736-master-03ab82a` 在 `RUN pip install '.[web]'` 失败，三次 Kaniko
  重试分别卡在 `prompt_toolkit`、`rich`、`pymupdf`（69 MB）下载超时；属于构建期公网 PyPI 网络问题。
- 修复：`Dockerfile` 增加 `ARG PIP_INDEX_URL=https://mirrors.aliyun.com/pypi/simple/`（可被各环境覆盖）、
  `PIP_DEFAULT_TIMEOUT=120`，并把安装改为 `--retries 20 --timeout 120 --prefer-binary`。
- 镜像/运行逻辑不变；仅构建网络策略调整。

### 2026-12-04 渲染补救留在原分析回合

- 取数后需要补做结构化表格或图表时，补救提示只进入模型上下文，实时网页与历史预览均不显示为用户问题。AgentKit 和储小策的历史恢复将旧记录中误分轮的答复与结果合回原问题，保留原历史文件。
- 更新共享历史投影、网页事件过滤及两个工作台的构建产物，增加实时发送、消息恢复、旧 HTML 与后端投影回归。规格见 [AgentKit 工作台](../docs/specs/workbench-agentkit-ontology-consumption.md)。
- 验证前端 86 项、后端 32 项通过。现有 PDF 上传用例在定向环境缺少 PyMuPDF 时跳过。

### 2026-12-04 本体平台工具强制走 API：关系查询改 opencypher、远程模式禁用 SQL

- `Ontology-RelationQuery` 改为调用平台 `POST /api/v1/analysis/meta/query` + `analysisConfig.language=opencypher` +
  `paramsList:[{codes:[...]}]`，解析 `sourceCode/relationType/relationProperties/targetCode`；pdt 实测该接口 200。
- 远程本体模式下 `Ontology-FactQuery`、`ListTables`、`DescribeTable` 的 executors 改为拒绝执行，返回
  “禁止手写 SQL/直连数据库，请使用平台 API”；本地 Excel/SQLite 模式不变。
- `RemoteOntologyClient.data_query` 移除旧 `/agent/doris/query` SQL 回退，只调用平台
  `/api/v1/analysis/data/query`；失败时如实返回平台错误。
- Agent 提示与技能工具说明同步标注远程模式限制。
- 验证：新增 4 项 API/守卫测试；关系、策略、入口等 182 项回归通过。

### 2026-12-04 会话历史增加 PostgreSQL 镜像（ded_public）

- 新增 `bi_agent/web/conversation_pg.py`：`CONVERSATION_STORE=postgres` 时把会话快照 upsert 到
  `ywln_gov.ded_public.bi_agent_conversations`（`kind/id/title/payload jsonb/updated_at`），
  并在启动时把 PG-only 记录还原到 `dataset/conversations` 与 `dataset/analysis360-history`。
- 文件仍是运行时主存储；PG 不可用只告警，不影响聊天。连接参数优先 `CONVERSATION_PG_*`，
  缺省复用 `PROCESS360_PG_*`（181:32444 / ywln_gov / ded_public）。
- 已在 181 的 `ywln_gov.ded_public` 实际建表并完成 insert/select/delete 验证；pdt 部署时需在
  运行环境设置 `CONVERSATION_STORE=postgres`（以及 PROCESS360 凭据）。
- 测试：镜像配置、upsert SQL、启动恢复（保留较新的本地文件）、文件存储保存触发镜像 4 项通过。

### 2026-12-04 放开远程模式 SQL 查询

- 撤销远程模式下对 `Ontology-FactQuery` / `ListTables` / `DescribeTable` 的拒绝执行：SQL 工具恢复可用，
  `RemoteOntologyClient.data_query` 恢复 `/agent/doris/query` 的 404 回退。
- 关系查询继续使用平台 opencypher API（不回退）；Agent 提示中的“禁止手写 SQL”限制移除。
- 测试：关系查询与 SQL 恢复 4 项、会话 PG 镜像 4 项通过。

### 2026-12-04 工具调用标题行恢复“工具名 + 一行简介”

- `frontend/agentkit/toolPreview.js`：按工具名/入参生成可读简介（query/term/metric/entity/table、
  指标编码、维度等）；`Ontology-FactQuery` 只展示 `query_description/description/purpose/question`
  等人工描述，**不把 SQL 放到标题行**，SQL 仍在展开详情里。
- `ToolGroup.jsx` 标题行改为“工具名 + 简介 + 状态/耗时”，简介单行省略；新增 `.ak-tool-preview` 样式。
- 指标模式优先从工具结果的 `scope.metrics[].display_name` / `semantic.metric_names` 读取中文名；
  拿不到名称时不显示 `B01/B02` 这类编码，关系查询显示“关系查询”。
- `MetricCalculation` 支持编码优先：`B02` 这类编码先走 `Indicator WHERE code` 精确命中，再按名称搜索；
  标题行从返回的 `[B02] 商机总预测金额` 提取中文名。
- `MetricCalculation` 命中单个指标后直接调用平台 `analysis/data/query` 取数，在定义后附
  “平台取数结果/平台取数失败”，不再只返回指标定义。
- 工具标题行去掉“已完成 · Nms”“第 N 次执行”，只保留工具名 + 简介；错误仍在展开详情。
- 重新构建 `workbench-agentkit.*` / `workbench-assistant.*`。
- 测试：简介生成 3 项（含 FactQuery 不显示 SQL、空参数/字符串入参）；DOM 3 项通过。
