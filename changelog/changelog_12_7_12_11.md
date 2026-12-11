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
- 结果独立表复用会话 PostgreSQL 的连接配置，原型与正式结果按数据集隔离。当前联调样例覆盖
  24 个 `cardId`、26 个节点或卡片场景，总裁和产品部合计 52 组请求，含图表、透视表、客户弹窗和独立明细表。
- 卡片读取在程序内指定 `prototype` 数据集，使用标准启动方式即可读取已入库的联调结果。
- 生成器用接口文档核对请求范围和响应结构，从完整原型样例取得文案和明细。明确共用的
  视角按文档补齐，校验失败时停止输出。PDT 样例已按仓库完整版本恢复。
- 12 月 11 日，商机、订单、交付分析统一查询 `opportunity-order-delivery-analysis`，
  以 `node.nodeId` 区分节点，沿用原有结果的存储范围。增长与转化洞察按条返回联动 `templateId`。
  战略客户、重点客户和本年无预测的总结表统一为 MWh 电量、百分比覆盖率，嵌套商机明细金额使用万元。
- 12 月 11 日新版契约将三张结构变化图改为累计月份，客户分组、总裁区域与产品部销售部使用对应序列名。
  收入确认风险下的出货确认 `recognition-unplanned-ship` 返回总结和未按计划出货 TOP10，
  计划偏差 `plan-deviation` 返回计划内减量、计划外增量两条亿元序列。旧版电量占比、生产偏差、
  TOP5 订单明细及独立收入确认明细退出新版联调，兼容的存量结果继续可读。
- 增长风险市场页新增 `market-region-growth` 和 `market-share`。市场规模使用预测年份区间，
  返回产品类型堆叠柱和区域透视表。市场份额使用年度区间，返回 TOP3 厂商份额折线及出货量透视表。
  两个视角各新增两组联调样例。
- 主要文件为 `bi_agent/cockpit/component_results.py`、`bi_agent/cockpit/router.py`、
  `bi_agent/cockpit/component_contract.py`、`scripts/build_cockpit_prototype_fixture.py` 和
  `API/cockpit-component-results.md`。
- 最新文档的 52 组样例通过校验，56 项相关测试通过，覆盖 PostgreSQL 写入与 HTTP 回读、
  按节点隔离和图表字段。四组市场卡夜间发布结果在隔离库中按各自的年度或预测区间正常回读。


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

### 2026-12-08 规则引擎：业务规则只读展示，执行脚本 / 输出模版迁出代码并可编辑、导入、由 Agent 生成

- 新增规则引擎页面 `/rule-engine`（主服务同一端口，接口 `/api/rule-engine/*`）：按本体列出「业务规则」页全部规则，
  规则属性只读展示（全部列）并列出引用它的风险 / 问题 / 根因 / 指标；执行脚本（受限 Python `judge(ctx)`）和
  输出模版（`{{ }}` / `{% if %}` / `{% for %}`）可编辑、校验、试运行、保存、查看修改历史、恢复内置版本。
  覆盖三个本体：商机获取节点 V3（1117）、销售额／出货量共同问题分析 V4、流程360全局本体 v2.1。
- 驾驶舱写死在代码中的规则判断和文案迁入规则引擎：「销售额／出货量共同问题分析」卡的 14 个问题
  （IS01～IS13、DQ01～DQ05）和 11 个根因（RC01～RC06、RC08～RC12）共 25 条规则，「商机获取」风险卡的
  RK01（BR-A01）、RK06（BR-A06）、RK11（BR-A11）。卡片只准备输入和证据，成立 / 等级 / 文案由规则引擎给出；
  规则无法运行时显示为“数据不足”并写明原因，不回退到代码判断。迁移前后在随机输入上逐项比对一致
  （销售额／出货量 400 组、商机 300 组，0 差异）。修改规则后卡片配置摘要随之变化，下一次刷新即生效。
- 输出模版为**语义输出**（2026-12-09 修订）：针对引用该规则的风险 / 问题 / 根因，按该行「术语规范」输出一句话结论
  （全局本体 v2.1 的术语规范列，如“沿用本行风险名称。仅在触发条件成立时输出。”“证据不足标记“待核实””；1117、V4 无该列时按
  v2.1 同类约定）。页面新增「语义输出对象与术语规范」卡片，模版可用 `element` / `elementName` / `elementCode`；试运行显示
  是否符合术语规范，保存、模版导入、Agent 提交草稿不符合时拒绝（一句话、成立时沿用本行名称、仅成立时输出、证据不足标记待核实）。
  内置 28 条模版改为“名称：要点。”一句话（如“商机预测覆盖不足：金额目标…，缺口率 50.0%；电量目标…。”），驾驶舱风险 / 问题 /
  根因描述随之变化；商机卡模型根因校验比较风险结论时去掉开头的风险名称，避免提及风险名称被误判为复述。
- 模版导入 / 导出：下载「业务规则 + 输出对象（只读）+ 执行脚本 + 输出模版」Excel，或在本体工作簿业务规则页加后两列后导入；
  先预览后导入，只更新两列，本体属性不一致时提示并忽略，错误行不导入。
- Agent 生成：页面右侧对话框调用 open-claude 新增的 `rule-engine` Agent，以整个本体为上下文（全局本体超长页按
  清单列出、用工具读取），可读取规则与测试输入、测试脚本、提交草稿；草稿由人应用并保存。
- 保存内容写入 `dataset/rule_engine/`（`RULE_ENGINE_DIR` 可改），每次保存追加历史；客户交付面默认不开放，
  `RULE_ENGINE_CUSTOMER=1` 时开放。流程360全局本体暂无运行时调用方，脚本仅可编写、测试与导出。
- 主要文件：`bi_agent/rule_engine/`、`bi_agent/web/static/rule-engine/`、`.claude/agents/rule-engine.md`、
  `scripts/build_rule_engine_catalog.py`、`bi_agent/cockpit/{sales_shipment,opportunity_v2}.py`、
  `bi_agent/cockpit/opportunity_judgement.py`、`bi_agent/web/{app,customer}.py`、`docs/rule-engine.md`、`DEPLOYMENT.md`、
  `tests/test_rule_engine.py`。

### 2026-12-08 修复：本机新版 Starlette 下所有请求 500

- `_AppRootPathStripMiddleware` 的构造参数由 `inner` 改名为 `app`：Starlette 以 `cls(app=..., **options)`
  构建中间件，旧参数名导致 fastapi 0.111 / starlette 0.37 环境下 `/healthz`、`/workbench`、`/rule-engine`
  等全部返回 500（`unexpected keyword argument 'app'`）。行为不变。
- 本机无 Doris 配置时可用 `python -m bi_agent.web --port 8765 --db dataset/databases/HyperFusion.db` 启动；
  已验证 `/healthz`、`/workbench`、`/rule-engine`、`/api/rule-engine/*` 返回 200。
- 主要文件：`bi_agent/web/app.py`。

### 2026-12-11 驾驶舱卡片证据生成与正式结果写库

- 夜间作业通过 `scripts/publish_cockpit_components.py` 消费按视角、日期和组织范围提供的业务证据快照，
  加载本地本体和 V1.6 需求定义。首批生成增长总结、增长洞察、`plan-deviation` 金额图及
  `recognition-unplanned-ship` 出货确认总结和明细。
- 市场卡支持按年接收产品与区域规模预测，按月接收全球及厂商出货。写入前校验证据覆盖、规模合计、
  市场份额数据范围和图表字段。两张卡复用会话数据库已有的结果表，以各自筛选区间写入 `published`。
- 程序按规则计算覆盖率、待确认收入、滞留 TOP10 和月度计划偏差。增长分析可由现有模型选择有依据的证据和候选根因。
  成功后批量写入会话 PostgreSQL 的 `published` 数据集，继续保留 PDT 使用的 `prototype` 数据。
- 使用实际工作簿和隔离 PostgreSQL 验证两年、两种视角共 16 组发布及回读，核对重复提交和原型隔离。
  取数快照和卡片映射见 `API/cockpit-component-results.md`。
