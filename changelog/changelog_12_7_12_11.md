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

### 2026-12-09 驾驶舱 AI 卡片读取接口及原型联调

- 新增 `POST /api/cockpit/ai-components/query`。风险卡片组、总结卡片、风险洞察和风险分析
  共用接口，按必填的卡片业务 ID（`cardId`）、组件放置路径、视角、筛选和业务节点精确读取
  已发布数据。同一组件位置可按不同 `cardId` 读取各自的结果。
- 结果独立表复用会话 PostgreSQL 的连接配置，原型与正式结果按数据集隔离。提供 20 组原型
  联调请求、导入脚本和接口说明，覆盖总裁与产品部视角。
- 主要文件为 `bi_agent/cockpit/component_results.py`、`bi_agent/cockpit/router.py`、
  `scripts/seed_cockpit_component_results.py` 和 `API/cockpit-component-results.md`。
- 验证通过 75 项相关测试，覆盖同一位置不同卡片 ID 的独立读写，另用独立 PostgreSQL 经导入脚本
  和真实 HTTP 验证了全部 20 组原型请求。
