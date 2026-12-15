# Cockpit 助手接入共享分析链路

储小策独立助手、嵌入对话和卡片深度分析使用 Workbench 的 `bi-analyst`、六步 SOP、工具名称和 SSE 事件。储能业务口径由项目 Skill 提供。会话按服务端租户及 MAL 的 `userAccount` 归属访问，继续使用原会话 ID、PostgreSQL 历史表和修订号。两种入口使用同一会话时，可以继续聊天和恢复待澄清。

| 能力 | 工具与数据合同 |
| --- | --- |
| 范围及澄清 | `Ontology-SemanticQuery` 定位风险、根因、指标和业务实体，`Ontology-TermDisambiguate` 区分候选，`AskUser` 补齐期间或确认口径。卡片首轮定位、说明并等待确认。 |
| 本体命中及下钻入口 | `MetricCalculation` 查指标定义，`Ontology-EntityDescribe` 和 `Ontology-RelationQuery` 返回登记关系、证据要求及建议元数据。点击命中可通过 Cockpit 登录入口读取同一储能本体子图。 |
| 计算 | `Ontology-MetricQuery` 使用会话绑定的储能 PostgreSQL 数据源和既有登记清单，保留启用状态、范围、模板绑定、观察日、返回维度、数据质量、预算和证据来源。 |
| 明细 | `Ontology-FactQuery` 使用登记关系和已有证据的来源关联列，保留最大下钻深度和行数限制。存量快照和新查询均校验来源列及范围。 |
| 交付 | Workbench 的证据校验、`TableGenerate`、`ChartGenerate` 和 `ChartGenerateMultiDim` 承载结论、表格、图表。Skill 规定风险裁决、核查建议和同口径复检。 |

储能会话只允许绑定的工具执行器。登记查询和关系读数由服务端验证，输入只允许登记参数，手写 SQL、未经绑定的 Workbench 数据源和失败后跨源补数均拒绝。Cockpit 的客户端继续访问 `/api/analysis360/*`，前端通过共享组件呈现工具详情。旧版深度分析入口也使用共享 Agent，历史记录里的 `G360*` 名称保持可读。

退役验收包含 C01/T011、Q015 同期间组合指标、停用查询、按证据关联列下钻、一对多汇总、旧快照和澄清恢复、跨用户访问、卡片首轮暂停、真实工具名产生的 SOP 轨迹及子图路由。新回合不会注册、执行或显示六个旧工具。既有数据与记录原地恢复。
