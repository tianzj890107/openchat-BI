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
