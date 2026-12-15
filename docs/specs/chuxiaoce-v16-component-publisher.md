# 储小策 V1.6 总裁视角 / 产品部视角卡片生成说明

本文说明 `bi_agent/cockpit/component_publisher.py` 如何依据亿纬锂能四份工作簿生成全部 38 条 AI 分析需求对应的 24 个组件（26 个查询范围），以及两个视角在实现上的差异。

## 一、输入工作簿

| 工作簿 | 使用位置 |
| --- | --- |
| `docs/亿纬锂能/储小策分析需求说明书_总裁视角_V1.6.xlsx` | 总裁视角看板需求与 38 条 AI 分析需求（触发条件、等级、阈值、AI 分析方向） |
| `docs/亿纬锂能/储小策分析需求说明书_产品部视角_V1.6.xlsx` | 产品部视角看板需求与 38 条 AI 分析需求 |
| `docs/亿纬锂能/本体元模型模板-v.0.0.2-总裁一阶段业务语义-20261211.xlsx` | 总裁视角业务术语、业务规则、风险、根因 |
| `docs/亿纬锂能/本体元模型-产品部一阶段差异补充-20261211.xlsx` | 产品部视角差异补充规则、风险、根因 |

定义加载入口：`bi_agent/cockpit/component_workbooks.py:load_definitions`。
规则校验与分级入口：`bi_agent/cockpit/component_rules.py`。每个在用规则都会校验本体中存在对应规则编码；可从本体解析的阈值（R017/R054、R025/R027、R081/R043/R073、R058、R057、R059、R060、R080、R083—R086 等）会核对阈值文本，工作簿口径变化时生成直接失败，不会静默漂移。

## 二、卡片映射（38 条 AI 需求 → 24 个 cardId / 26 个查询范围）

| V1.6 模块/场景 | 生成 cardId |
| --- | --- |
| HOME-01 增长风险·有效商机覆盖率、客户、商机、推新 | `growth-summary`、`growth-insight` |
| HOME-01 市场·区域规模与增速 | `market-region-growth` |
| HOME-01 市场·份额 | `market-share` |
| HOME-02 转化风险·平均转化周期及六阶段 | `conversion-summary`、`conversion-insight` |
| HOME-02 商机转化风险明细 | `opportunity-conversion-details` |
| HOME-02 商机流失风险明细 | `opportunity-loss-details` |
| OV-01 商机/订单/交付问题概览 | `sales-shipment-summary` |
| HOME-01/02 首页五类风险卡中的增长、转化 | `overview-risks` |
| OPP-01 目标达成风险、OPP-02 商机覆盖风险、OPP-03 商机转化风险 | `opportunity-order-delivery-analysis`（nodeId `2109840325158682625`） |
| ORD-01 价格恶化风险（产品、红区、大客户） | `opportunity-order-delivery-analysis`（nodeId `2109840573998350338`）中的 `price`；`average-price-trend`、`red-zone-average-price-trend`、`key-customer-sales-price-trend` |
| ORD-02 结构变化风险（产品、客户、区域/销售部） | `opportunity-order-delivery-analysis` 中的 `structure`；`product-mix-summary`、`customer-mix-summary`、`regional-sales-mix-summary` |
| DEL-01 产销协同风险（预测偏差、产能偏差） | `opportunity-order-delivery-analysis`（nodeId `2109840696539136002`）；`plan-deviation-summary`、`capacity-deviation-summary` |
| DEL-02 收入确认风险（未按计划出货、计划偏差） | `recognition-unplanned-ship`、`plan-deviation` |
| OPP-02 客户风险明细（战略、重点/重要、本年无预测） | `strategic-customers-summary`、`key-customers-summary`、`no-opportunity-summary` |

每个 builder 的输出都带 `title/content`、`items`、表格或图表 `datasets`，并经过 `ComponentPublication` / `component_contract.py` 的契约转换后写入 `published` 数据集。
组件读取接口默认改为读取 `published`（`component_results.READ_DATASET = "published"`），原型样例仍隔离在 `prototype` 数据集。

## 三、两个视角的差异

所有数值计算、判级和卡片数据结构共用一套代码；差异来自两份 V1.6 需求说明书与两份本体工作簿，集中在以下位置：

| 差异点 | 总裁视角 | 产品部视角 | 实现位置 |
| --- | --- | --- | --- |
| OPP-01 组织维度标签 | `产品部` | `销售部` | `component_overview.py: target_facts` |
| HOME-01 客户风险统计范围 | 战略大客户、重要大客户两类 | 战略大客户、核心大客户、重要大客户、产品线大客户四类 | `component_customers.py: growth_customer_facts` |
| OPP-02 客户分级拆解 | 战略大客户、重要大客户两类 | 战略大客户、核心大客户、重要大客户、产品线大客户四类 | `component_overview.py: coverage_facts` |
| `key-customers-summary` 页签范围 | 重要大客户（含重点客户口径） | 重点客户（核心大客户、重要大客户、产品线大客户） | `component_customers.py: build_customer_summaries` |
| ORD-02 组织维度结构 | 区域：国内/海外；节点分析标签“区域结构变化” | 销售部：运营商销售部/集成商销售部；节点分析标签“销售部结构变化” | `component_orders.py: _structure_dimensions` |
| 结构风险客户关注线主体 | 战略客户/战略大客户≤40% | 重要大客户≤40% | `component_orders.py: _customer_mix_content` |
| DEL-01 产能偏差组织标签 | 产品部 | 销售部 | `component_delivery.py: _coordination` |
| HOME-01 市场维度 L4 条件 | 除增速放缓、份额下降外，市占排名下降也归 L4 | 不含市占排名下降条件 | `component_market.py: market_dimension_level` |
| 证据快照范围 | 由 `viewpoint` 与筛选条件约束；`department` 维度按视角提供产品部或销售部行 | 同左，取数范围为当前产品部及有效所属销售部 | `component_evidence.py` |

其余差异（例如销售部汇总层与 10 个末级销售部不可重复相加、业务对象粒度、指标口径）由数据取数快照准备阶段按各视角本体工作簿的范围与待确认项落实；卡片生成器不会跨视角复用错误粒度的汇总行。

## 四、阈值与边界约定

程序严格按 V1.6 风险等级列实现；以下边界在说明书中未完全明示，当前实现采用统一约定并保持可测试：

- 升序严重度分档统一采用“下界包含、上界包含于最高档表述为 ≤ 的档位”，例如 ASP 降幅 `<5%` L1、`[5%,10%)` L2、`[10%,20%]` L3、`>20%` L4；超期占比 `>40%`、严重超期占比 `>50%` 才进入 L4。
- 阶段超期占比分母采用同阶段未完成电量；`overdue_gwh` 包含严重超期，`severe_gwh` 为其子集（与 R025“全部超期量=普通超期量+严重超期量”一致）。
- 推新：重点产品有完整 L1–L4 分档；系统类、新产品只有 `<20%`/`<5%` 触发线，若仅这两项触发而缺少分档，整卡等级留空（待评估），不补造。
- 合同签订整卡 L1–L4 待业务确认（R030），只输出正常/超期/严重超期状态与事实，等级为空。
- 计划偏差幅度按 V1.6 ORD/DEL 行采用 1%、3%、5% 分档（R086）；未按计划出货金额占比按 R081。
- 市场分档：`global` 的“增速放缓”取预测末年增速较上年回落（百分点），“分区域”取区域末年同比低于全球末年同比（百分点），“份额”取 EVE 最新月份份额环比（百分点）及与 TOP3 其他厂商份额差变化；总裁视角额外按 V1.6 row 4 将市占排名下降纳入 L4。这些边界待业务最终确认后，只需调整 `component_rules.py` 与对应测试。
- 展示单位：金额大额统一按亿元展示（内部按元计算），电量概览按 GWh、客户明细按 MWh；`plan-deviation` 保留 V1.6 要求的“计划内减量/计划外增量”两条金额序列（亿元）。

## 五、证据快照扩展字段

在原有 `growth` / `delivery` / `market_forecast` / `market_shipments` 基础上新增（均为可选，缺失时对应卡片不生成或相关项显示待评估）：

- `growth.coverage_breakdown`、`growth.launch`
- `conversion`：`current_avg_days`、`previous_avg_days`、六阶段 `stages`、`bids`、`lost`、`unsigned_top`
- `customers`：客户、分级、目标、已签/未签预测、已下单、销售代表、预测完整性、商机子表
- `targets`：总体与 `department` / `region` / `customer` / `product` 拆分的目标、实绩/预测
- `orders`：月份、型号、客户、客户分级、金额、电量、审批毛利率（红区按 `<12%`）
- `shipments`：月份、产品类型、客户分级、区域、所属销售部、发货电量
- `coordination`：月份、客户、销售代表、属于视角的组织、销售预测、实际订单、产能分配
- `delivery.previous_pending_yuan`（可选）

所有模型校验见 `bi_agent/cockpit/component_evidence.py`，例如订单红区标记与毛利率一致性、阶段严重超期不得超过超期、各业务域月份须落在查询期内且覆盖截至观察日的月份、客户/商机/丢单主键去重等。

## 六、验证

```bash
python -m pytest tests/test_cockpit_component_v16.py tests/test_cockpit_component_publisher.py tests/test_cockpit_component_results.py -q
```

`tests/test_cockpit_component_v16.py` 使用真实四份工作簿对两个视角各生成全部 24 个 cardId（26 个范围），并覆盖所有规则边界、视角差异、EVE 在 TOP3 外的四家展示、未定义分档不补造等级、空态及证据校验。
