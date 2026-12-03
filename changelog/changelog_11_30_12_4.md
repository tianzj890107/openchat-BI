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
