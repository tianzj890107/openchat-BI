# eimosp-ontology-agentic-analytics 变更记录（2026-12-07 至 2026-12-11）

> 本文档记录 2026-12-07（周一）至 2026-12-11（周五）当周的最终变更，
> 按周直接维护，不再创建日报。2026-12-06（周日）建立；周末完成的变更按规则并入本周。

## 维护规则

- 当周变更直接写入本文档，不创建日报文件。
- 每次发布或一组相关修改合并为一条记录，不记录中间尝试。
- 每条记录说明用户可见变化、涉及页面/场景和主要文件，并注明改动时间。
- 未完成、未验证的事项不要写成已完成。

## 本周变更

### 2026-12-06 360 智能分析对话框切换到《流程360全局本体 v2.1 元数据对齐版》

- 驾驶舱「储小策智能助手」与穿透式卡片「深度分析」打开的 360 对话，分析本体由
  《亿纬锂能_流程360全局本体_无投标_V1.0》替换为《亿纬锂能_流程360全局本体_v2.1元数据对齐版》；
  `resolve_scope` 等返回的 `versions.ontology` 同步为新名称。
- 新本体规模：10 个流程活动（新增 BA08 合同签订、BA09 排产）、136 项指标、24 项风险、24 项根因、
  26 项建议、40 条分析链、40 条证据与复检；实体与关系改用 v2.1 编码（`LE0000xx`、`REL000xxx`，
  共 49 条已映射物理表与字段的实体关系，不再有「CRM引用候选」类关系）。
- 门槛随 v2.1 收紧：「查询注册 · v2.1 依赖核对」标为「待补映射｜缺表」且原本可执行的查询
  （Q001、Q017）改为 `pending` 阻断并返回缺表原因；MOCK 配置与待验收诊断查询的阻断规则不变
  （启用 143 / MOCK 31 / 待验收 5）。风险携带「分析启用边界」（RK-GF01、RK-GF02、RK-GP01
  依赖未纳入 v2.1 的财务或业绩实体，RK-V01—RK-V06 为新增拟议分析链），指标携带「v2.1 接入状态」。
- 主要文件：`docs/亿纬锂能/亿纬锂能_流程360全局本体_v2.1元数据对齐版.xlsx`（新增源工作簿，V1.0 工作簿保留）、
  `scripts/build_analysis360_config.py`、`bi_agent/analysis360/assets/global-ontology.json`（重新生成）、
  `.claude/agents/analysis360.md`、`docs/analysis360.md`、`tests/test_analysis360.py`。
- 验证：`tests/test_analysis360.py` 非端点用例 34 项通过；`TestHandoffEndpoints` 5 项与
  `test_customer_cockpit_entrypoint.py` 1 项在改动前即因本机 starlette 版本不兼容失败，与本次无关。

### 2026-12-07 测试基建：force-exit 运行器与不变量属性测试

- 发现 `node --test tests/*.test.mjs` 会因子进程残留的 jsdom 句柄永不退出（实测 >10 分钟无输出）；
  新增 `scripts/run_node_tests.sh` 统一加 `--test-force-exit`，同一批 246 项 19 秒完成。
- 新增 `tests/property_invariants.test.mjs`（随机化属性测试，无外部依赖）：
  handoff URL 往返一致、缺 anchor 的激活交接必须 invalid、任意查询串解析不抛异常、
  storage key 稳定且按 handoffId 唯一、会话恢复幂等。
- 这些性质对应此前真实修复过的问题（预填/交接/缓存失效），失败可复现（固定 LCG 种子）。

### 2026-12-09 驾驶舱 AI 卡片读取接口及原型联调（2026-12-11 更新）

- 新增 `POST /api/cockpit/ai-components/query`。四类 AI 卡片及独立明细表共用接口，
  按卡片业务 ID（`cardId`）、视角、筛选精确读取已发布数据。成功业务码统一为 200。
- PDT 前端经网关调用 `POST /api/ontology-agentic-analytics/api/cockpit/ai-components/query`。
  本地验证网关路径和直连路径均可到达卡片接口，7 项应用前缀测试通过。
- 入参示例以注释保留旧版 `componentId` 和 `embedPath` 原值，供前端对照。
- 结果独立表复用会话 PostgreSQL 的连接配置，原型与正式结果按数据集隔离。联调样例覆盖
  23 个 `cardId`、25 个节点或卡片场景，总裁和产品部合计 50 组请求，含图表、透视表、客户弹窗和独立明细表。
- 卡片读取在程序内指定 `prototype` 数据集，使用标准启动方式即可读取已入库的联调结果。
- 生成器用接口文档核对请求范围和响应结构，从完整原型样例取得文案和明细。明确共用的
  视角按文档补齐，校验失败时停止输出。PDT 样例已按仓库完整版本恢复。
- 按 12 月 9 日总裁与产品部原型同步 50 组样例的文案、指标和明细。原取消／变更趋势 ID
  沿用，改为计划偏差金额折线图，返回计划内减量和计划外增量两条亿元序列。
- 12 月 11 日，商机、订单、交付分析统一查询 `opportunity-order-delivery-analysis`，
  以 `node.nodeId` 区分节点，沿用原有结果的存储范围。增长与转化洞察按条返回联动 `templateId`。
  战略客户、重点客户和本年无预测的总结表统一为 MWh 电量、百分比覆盖率，嵌套商机明细金额使用万元。
- 主要文件为 `bi_agent/cockpit/component_results.py`、`bi_agent/cockpit/router.py`、
  `bi_agent/cockpit/component_contract.py`、`scripts/build_cockpit_prototype_fixture.py` 和
  `API/cockpit-component-results.md`。
- 83 项相关测试通过，覆盖图表与完整明细、卡片范围隔离、读取旧版存储和生成器错误阻断。
  PDT PostgreSQL 与线上 HTTP 的 50 组出参均逐条比对通过，两种视角的金额序列通过前端折线图数据接入验证。
- 12 月 11 日按新版接口文档校验 50 组样例。48 项相关测试通过，覆盖新旧节点范围、原型完整数据、
  旧记录补齐联动字段和夜间发布出参。用隔离 PostgreSQL 回放新版请求，两年、两个视角共 100 组旧版结果
  均可正常读取。PDT 线上结论为 12 月 10 日原型联调记录。


### 2026-12-10 PDT 镜像构建复用 Python 依赖层

- `requirements-docker.lock` 固定 PDT 已验证的运行依赖及应用构建工具版本。`Dockerfile`
  先安装锁定的第三方依赖，再复制源码，离线安装应用并执行 `pip check`。
- 在本地隔离镜像仓库用 Kaniko 构建两次 Linux/AMD64 镜像。第二次仅修改驾驶舱卡片样例，
  移除依赖包来源后仍成功命中第三方依赖层。PDT 所需的 Kaniko 缓存参数记录在 `DEPLOYMENT.md`。

### 2026-12-10 依赖基础镜像（构建提速）

- 新增 `Dockerfile.deps` 与 `scripts/build_deps_image.sh`：把 `requirements-docker.lock` 的依赖装进
  `eimosp-ontology-agentic-analytics-deps:deps-<lock hash>`，业务 `Dockerfile` 默认 `FROM` 该镜像，
  构建时不再从 PyPI 下载依赖；`BASE_IMAGE` 可回退到 `python:3.13-slim` 走在线安装。
- 背景：PDT Kaniko 无层缓存时每次重下约 145 MB（`pymupdf 2.2` 69 MB、`onnxruntime` 27.8 MB、
  `numpy` 15.7 MB），实测 28 分钟；改用预置依赖镜像后预计 2–3 分钟。用法与回退写入 `DEPLOYMENT.md §0.1`。

### 2026-12-11 驾驶舱卡片证据生成与正式结果写库

- 夜间作业通过 `scripts/publish_cockpit_components.py` 消费按视角、日期和组织范围提供的业务证据快照，
  加载本地本体和 V1.6 需求定义。首批生成增长总结、增长洞察、计划偏差金额图及收入确认总结和明细。
- 程序按规则计算覆盖率、待确认收入、滞留 TOP10 和月度计划偏差。增长分析可由现有模型选择有依据的证据和候选根因。
  成功后批量写入会话 PostgreSQL 的 `published` 数据集，继续保留 PDT 使用的 `prototype` 数据。
- 使用实际工作簿和隔离 PostgreSQL 验证两年、两种视角共 16 组发布及回读，核对重复提交和原型隔离。
  取数快照和卡片映射见 `API/cockpit-component-results.md`。
