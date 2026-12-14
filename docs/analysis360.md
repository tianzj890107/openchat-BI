# 储小策智能助手与 360 深度分析

Cockpit 的储小策智能助手、首页嵌入对话和卡片深度分析使用 Workbench 的 `bi-analyst`、六步 SOP、工具调用事件和 AgentKit 组件。储能经营口径来自项目 Skill。业务数据来自《亿纬锂能_流程360全局本体_v2.1元数据对齐版》的登记清单及绑定的 PostgreSQL 只读数据源。

- `/cockpit/assistant` 是可分享的独立助手页。Cockpit 首页通过 `/cockpit/assistant/sessions` 嵌入当前对话。
- 卡片「深度分析」携带条款、期间和快照数值。首轮在全局本体定位条款、说明对应关系，再用 `AskUser` 等待确认。后续回合进入取证、根因和复检。
- `/api/analysis360/chat`、`/api/analysis360/choice` 和历史接口沿用 Cockpit 登录和会话归属。独立页与嵌入对话共用 `bi_agent_analysis360_sessions`，旧会话可回看并续聊。
- 工作台常规数据源继续通过自身会话配置选择。客户交付入口使用 Cockpit 的接口和授权范围。固定卡片的分析由卡片服务继续执行，Process360 MCP 负责其五个治理场景。

## 工具与数据

| 用户动作 | 共享工具 |
| --- | --- |
| 查找风险、指标与活动，确认统计范围 | `Ontology-SemanticQuery`、`Ontology-TermDisambiguate`、`AskUser` |
| 查看定义、规则、候选根因和可用查询 | `MetricCalculation`、`Ontology-EntityDescribe`、`Ontology-RelationQuery` |
| 执行已登记的指标查询 | `Ontology-MetricQuery` |
| 按上一份证据的关联键取明细 | `Ontology-FactQuery` |
| 展示结果 | `TableGenerate`、`ChartGenerate`、`ChartGenerateMultiDim` |

登记的查询模板绑定经核对的参数、期间和观察日，按 SHA-256 校验版本。模拟、待验收和缺登记的查询直接返回原因。查询结果保留证据编号、来源、参数、质量和预览范围。关系下钻按已验收关系及证据中的登记关联列执行。每个范围最多查询 12 次、下钻 3 跳，单次预览 100 行。建议按当前证据状态生成草稿，沿用对象和口径复检。

本体变更通过 `python scripts/build_analysis360_config.py` 更新登记清单。只读业务数据源沿用 `PROCESS360_PG_*` 及既有 `WORKBENCH_PG_*` 回退配置。会话的登录归属与业务库可见范围分别由 Cockpit 网关和只读数据源配置限定。

[迁移规格](specs/cockpit-shared-analysis.md) · [储能经营分析 Skill](../.claude/skills/cockpit-business-analysis/SKILL.md) · [会话存储](specs/cockpit-session-postgres.md)
