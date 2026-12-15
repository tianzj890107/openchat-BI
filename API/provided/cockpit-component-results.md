# Cockpit AI 卡片读取接口

四类 AI 卡片和独立明细表共用一个 POST 接口，请求体为 `application/json`。

| 调用环境 | 请求路径 |
| --- | --- |
| PDT 前端经网关调用 | `/api/ontology-agentic-analytics/api/cockpit/ai-components/query` |
| 本地直连分析服务 | `/api/cockpit/ai-components/query` |

PDT 完整地址为 `http://pdt-dev.eimos.com/api/ontology-agentic-analytics/api/cockpit/ai-components/query`。前端和分析服务共用 PDT 域名，网关按 `/api/ontology-agentic-analytics` 把请求转发给分析服务。

- `cardId` 标识业务卡片或独立明细表，例如 `growth-summary`。总裁和产品部的同一业务卡共用一个 ID。
- `filters` 和 `viewpoint.value` 确定数据范围。筛选项可以换序，`viewpoint.label` 可用于展示。
- 5.1–5.3 共用 `cardId`，额外按 `node.nodeId` 匹配。后端发布时配置组件类型和出参结构。
- 示例以注释保留旧版 `componentId` 和 `embedPath`，方便对照页面配置。

```jsonc
{
  "cardId": "growth-summary",
  // "componentId": "ai-summary-card-a5ds22n1",
  // "embedPath": [],
  "filters": [
    {
      "identifierCode": "YWLN_D044",
      "operator": { "code": "BETWEEN", "type": "DATE" },
      "value": ["2025-01-01", "2025-12-31"],
      "valueType": "ABSOLUTE"
    }
  ],
  "viewpoint": { "label": "总裁视角", "value": "总裁视角" }
}
```

### 5.1–5.3 商机、订单与交付风险分析

三个节点统一发送 `cardId: "opportunity-order-delivery-analysis"`，沿用当前页面的 `filters` 和 `viewpoint`，并传入对应的 `node`。例如商机节点传 `"node": {"nodeId": "2109840325158682625", "nodeName": "商机"}`。

| 节点 | `node.nodeId` |
| --- | --- |
| 商机 | `2109840325158682625` |
| 订单 | `2109840573998350338` |
| 交付 | `2109840696539136002` |

`nodeId` 必须传字符串，缺失或未知时返回 `422 / 10001`。可选的 `nodeName` 用于展示。旧调用仍可使用原来的三个 ID，统一 ID 可读取已入库的历史结果。

### 4.1–4.2 风险洞察联动

`growth-insight` 和 `conversion-insight` 在各自的 `data.items[]` 中返回字符串 `templateId`。前端点击某条洞察时，取这一条的模板 ID，按当前视角和筛选联动。两种视角沿用下面的映射。

| `cardId` | `items[].id` | `items[].templateId` |
| --- | --- | --- |
| `growth-insight` | `market` | `2130840254333915137` |
| `growth-insight` | `customer` | `2130841647564263425` |
| `growth-insight` | `opportunity` | `2130853939575308289` |
| `growth-insight` | `launch` | `2130861804440567810` |
| `conversion-insight` | `opp-acquire` | `2130905319807696898` |
| `conversion-insight` | `tech-exchange` | `2130908147276103681` |
| `conversion-insight` | `quote` | `2130909103501918210` |
| `conversion-insight` | `solution-push` | `2130910624956334082` |
| `conversion-insight` | `bid` | `2130911646344855553` |
| `conversion-insight` | `contract-sign` | `2130912652461916161` |

### 2.4–2.6 客户总结和明细

战略客户、重点客户和本年无预测继续通过原 `cardId` 一次返回总结及 `data.datasets.table`。主表的规划目标、签单和未签单预测、预测合计、目标差距、已下单、订单缺口均使用带 `(MWh)` 的字段名。覆盖率为预测合计相对规划目标的百分比，目标为零时显示 `—`。子表从主表行的 `商机列表` 读取，表头在 `table.children.slots.tableFields`，电量、金额字段分别为 `本年预测电量（MWh）`、`本年预测金额（万元）`。数值单元格提供 `value`、`unit` 和 `formatValue`，缺少数据的单元格显示 `—`。

商机转化风险明细表和商机流失风险明细表各自传自己的 `cardId`，从 `data.slots.tableFields` 和 `data.rows` 取表。

### 2.10–2.12 结构变化堆叠图

三张总结卡从 `data.datasets["stacked-bar"]` 返回堆叠图。横轴 `月份` 使用「截至1月」至「截至10月」格式。下列序列名同时用于 `slots.valueAxis[].identifierCode` 和 `rows` 中的字段名，数值单位均为 `%`。

| 卡片 | 序列 |
| --- | --- |
| 产品结构变化 | 电芯、PACK、其他 |
| 客户结构变化 | 战略客户、重点客户、一般客户 |
| 总裁视角的区域结构变化 | 国内、海外 |
| 产品部视角的销售部结构变化 | 运营商销售部、集成商销售部 |

### 响应状态

| HTTP 状态 | 业务码 `code` | 含义 | 返回 |
| --- | --- | --- | --- |
| 200 | `200` | 成功 | `success: true`、`message: "ok"`、`data`。三类卡片组使用 `data.items`，总结卡使用 `data.title`、`data.content`，战略客户样例还含 `data.datasets`。 |
| 200 | `10003` | 无结果 | `success: false`、`data: null`，当前卡片及筛选范围暂无已发布结果（空态，不是接口故障）。 |
| 422 | `10001` | 参数错误 | `success: false`、`data: null`，`message` 指出入参问题。 |
| 503 | `10005` | 数据集未启用 | 当前部署未配置卡片结果读取。 |
| 503 | `10006` | 存储不可用 | 卡片结果库连接失败或查询异常。 |
| 403 | `10002` | 无权限 | 预留，当前由部署入口鉴权。 |

**业务码约定**：HTTP 状态描述传输层，前端一律以响应体的 `success` 与 `code` 为准。
`code` 为 200 才是成功；`10003` 是“查询成功但没有数据”，不得按接口故障处理；`5xx` 与 `10005/10006`
才是服务/配置问题。路由不存在时框架返回 `404 {"detail": "Not Found"}`，与业务码无关。
## 原型联调

1. 为联调服务配置现有会话 PostgreSQL（`CONVERSATION_PG_*` 或环境已有的会话配置），确保会话使用的 schema 已存在。
2. 在同一套环境配置下从仓库根目录运行 `python -m scripts.seed_cockpit_component_results`，将原型样例写入独立结果表 `bi_agent_cockpit_component_results`。样例写入 `prototype` 数据集，脚本可以重复运行。
3. 按常规方式启动联调服务。程序内的 `READ_DATASET` 默认读取 `published`（夜间卡片生成结果）；`prototype` 仅保留为原型样例数据集，与正式读取隔离。[联调样例](fixtures/cockpit-component-prototype.json)中每个 `requests[].request` 都可以发送到此接口。其 `payload` 对应 `payloads` 下的预期响应数据。

| 卡片 | 联调 `cardId` |
| --- | --- |
| 首页五类风险 | `overview-risks` |
| 增长风险总结 | `growth-summary` |
| 转化风险总结 | `conversion-summary` |
| 销售额／出货量问题概况 | `sales-shipment-summary` |
| 战略客户总结 | `strategic-customers-summary` |
| 重点客户总结 | `key-customers-summary` |
| 本年无预测客户总结 | `no-opportunity-summary` |
| 产品平均售价月度趋势 | `average-price-trend` |
| 红区订单产品平均售价月度趋势 | `red-zone-average-price-trend` |
| 大客户销售额增长与价格趋势 | `key-customer-sales-price-trend` |
| 产品结构变化 | `product-mix-summary` |
| 客户结构变化 | `customer-mix-summary` |
| 区域结构／销售部结构变化 | `regional-sales-mix-summary` |
| 计划偏差分析（金额折线图） | `plan-deviation` |
| 预测偏差分析（电量透视表） | `plan-deviation-summary` |
| 产能偏差分析 | `capacity-deviation-summary` |
| 出货确认分析（未按计划出货 TOP10） | `recognition-unplanned-ship` |
| 全球储能市场规模趋势分析 | `market-region-growth` |
| 全球市场份额分析 | `market-share` |
| 商机转化风险明细表 | `opportunity-conversion-details` |
| 商机流失风险明细表 | `opportunity-loss-details` |
| 增长风险洞察 | `growth-insight` |
| 转化风险洞察 | `conversion-insight` |
| 商机、订单、交付风险分析 | `opportunity-order-delivery-analysis`，各自传入 `node.nodeId` |

联调数据覆盖 24 个 `cardId`，按节点展开后为 26 项业务场景，总裁与产品部两种视角合计 52 组请求。订单取消与变更电量占比、生产偏差、TOP5 订单明细和收入确认独立明细表已退出新版联调范围。

运行 `python -m scripts.build_cockpit_prototype_fixture --check` 可用本地《AI组件出入参定义》校验 52 组入参与出参结构。生成器从完整原型样例取出参文案和明细，文档里的表格摘录用于说明字段。新增或调整联调卡片时，在完整原型样例中同步相应的视角、文案和数据。校验有错时，`--write` 和 `--out` 均停止输出。[完整原型样例](fixtures/cockpit-component-prototype.json)

### 2.18 出货确认分析

收入确认风险下的出货确认卡片传 `cardId: "recognition-unplanned-ship"`。一次返回 AI 总结和 `data.datasets.table`，包含按滞留天数降序排列的未按计划出货 TOP10。电量字段为 `计划出货电量（GWh）`，包含数字 `value`、`unit` 和 `formatValue`。滞留天数包含数字 `value` 和 `formatValue`。新版可读取同范围下先前以 `revenue-confirmation-summary` 发布的出货确认结果。

### 2.19 计划偏差金额折线图

收入确认风险下的计划偏差卡片传 `cardId: "plan-deviation"`。总裁和产品部用现有年度筛选及 `viewpoint` 区分数据。接口输出 `data.datasets.line`，以以下槽位绑定 `rows`。

| 槽位 | `identifierCode` 和行字段 | 单位 |
| --- | --- | --- |
| `slots.categoryAxis` | `月份` | 月 |
| `slots.valueAxis` 第一条 | `计划内减量` | 亿元 |
| `slots.valueAxis` 第二条 | `计划外增量` | 亿元 |

每个联调视角覆盖 1 至 10 月。金额单元格包含数值 `value`、单位 `unit` 和显示值 `formatValue`。新版可读取同范围下先前以 `order-cancellation-change-trend` 发布的兼容金额结果。电量预测偏差透视表仍通过 2.14 的 `plan-deviation-summary` 读取。

### 2.20–2.21 增长风险市场分析

两个视角的原型使用同一份全球数据，分别按各自的 `viewpoint` 发布和查询。日期范围仍参与精确匹配。

| `cardId` | 2026 联调日期筛选 | 折线或柱图 | 透视表 |
| --- | --- | --- | --- |
| `market-region-growth` | `["2026-01-01", "2030-12-31"]` | `data.datasets["grouped-bar"]`，年份 × 产品类型，规模单位 GWh，分组堆叠 | `data.datasets.pivotTable`，区域 × 年份，规模单位 GWh，含总计 |
| `market-share` | `["2026-01-01", "2026-12-31"]` | `data.datasets["grouped-line"]`，月份 × TOP3 厂商，份额单位 % | `data.datasets.pivotTable`，月份 × 厂商，出货量单位 GWh，含全球 |

### 夜间卡片生成和写库

本作业的发布阶段使用专用账号上下文，与 [交互入口传入的账号](mal-user-account.md) 分开。作业读取已有证据文件，业务取数若在独立进程完成，需由取数端对 MAL 请求设置对应账号。

作业按视角和日期区间消费一份业务证据快照。当前从本地的总裁／产品部本体工作簿及两份 V1.6 需求说明书加载定义。指标或明细快照由业务取数侧准备，生成任务与结果库连接各自独立。

| V1.6 场景 | 发布项 |
| --- | --- |
| HOME-01 增长风险 | `growth-summary`、`growth-insight`、`market-region-growth`、`market-share` |
| HOME-02 转化风险 | `conversion-summary`、`conversion-insight`、`opportunity-conversion-details`、`opportunity-loss-details` |
| OV-01 问题概览 | `sales-shipment-summary`、`overview-risks` |
| OPP-01/02/03 商机 | `opportunity-order-delivery-analysis`（商机节点）、三个客户总结 |
| ORD-01 价格 / ORD-02 结构 | `opportunity-order-delivery-analysis`（订单节点）、三张价格趋势、三张结构变化 |
| DEL-01 产销协同 | `opportunity-order-delivery-analysis`（交付节点）、`plan-deviation-summary`、`capacity-deviation-summary` |
| DEL-02 收入确认 | `recognition-unplanned-ship`、`plan-deviation` |

两个视角（`总裁视角`、`产品部视角`）共用同一套生成器，38 条 AI 分析需求对应 24 个 `cardId`、26 个查询范围。视角差异与阈值边界说明见 [储小策 V1.6 卡片生成说明](../../docs/specs/chuxiaoce-v16-component-publisher.md)。全部风险等级、阈值和事实由程序计算；推新系统类/新产品的缺失分档、合同签订整卡 L1–L4、仅因严重超期触发的平均转化周期均不补造等级，展示事实并标记待评估。

#### 业务证据快照

- 根字段为 `source_revision`、`viewpoint`、`filters`、`as_of`、`captured_at`，以及至少一个业务场景。
  `filters` 沿用查询请求，必传一条日期区间，额外组织等筛选应与证据范围一致。
  `as_of` 为业务观察日，`captured_at` 为带时区的取数时间，后者用于避免迟到的旧批次覆盖新结果。
- `growth` 提供 `forecast_gwh`、`annual_target_gwh`，可附 `observations`。
  每条观察含唯一 `id`、`dimension`（`market`、`customer`、`opportunity`、`launch`）、`label`、`value`、`unit`，以及业务证据支持的可选 `candidate_causes`。
  Agent 只可引用输入中的证据和候选原因。选中的原因标为待核查，正式置信度算法确认前显示待评估。
- `market_forecast` 可独立提供。每年一条，包含 `year`、`by_product_gwh`（大储、小储、其他）和 `by_region_gwh`。
  年份连续，区域范围跨年一致，按区域和产品的全球合计须一致（允许单元格舍入误差）。写入时以预测首年 1 月 1 日至末年 12 月 31 日作为日期筛选，沿用快照的视角及其他筛选条件。
- `market_shipments` 可独立提供。每月一条，包含 `month`（`YYYY-MM`）、`global_gwh`、`vendor_gwh`。
  沿用快照的单年度日期范围，取截至 `as_of` 的完整月份序列。每月提供相同的厂商集合及正数全球出货总量。
  TOP3 按查询期累计出货量排序，月度份额用厂商出货量除以当月全球出货量。
- `delivery` 提供同期累计 `sales_yuan`、按订单主键去重的 `unshipped_orders` 和按月份、型号、客户归集的 `plan`。
  订单提供 `order_id`、`customer`、`name`、`region`、`department`、`application`、`product_type`、`model`、`planned_mwh`、`planned_date`、`pending_yuan`、`salesperson`。
  计划记录提供 `month`（`YYYY-MM`）、`model`、`customer`、`actual_yuan`、`target_yuan`。
  月份须覆盖筛选范围截至观察日的全部月份。有证据的零值可以传 0，未完成取数的场景应视为作业失败。
- 全部 V1.6 场景所需的新增片段（均可选）：`growth.coverage_breakdown`、`growth.launch`、`conversion`、`customers`、`targets`、`orders`、`shipments`、`coordination`，以及 `delivery.previous_pending_yuan`。字段与校验规则见上述生成说明文档和 `bi_agent/cockpit/component_evidence.py`。

```bash
# 生成预览，适合对接取数样例
python -m scripts.publish_cockpit_components --evidence /path/to/evidence.json

# 定时作业使用已有会话数据库配置；可选传入批准使用的分析模型键
python -m scripts.publish_cockpit_components --evidence /path/to/evidence.json --publish

# 隔离联调可选用本地结果库，DSN 放在访问受限的文件中
python -m scripts.publish_cockpit_components --evidence /path/to/evidence.json --publish --result-dsn-file /path/to/test.dsn
```

可用 `--workbook-dir` 指定四份输入工作簿的位置，`--model` 接入已有分析模型，对增长证据及候选根因排序筛选。发布前先完成整份快照的生成和校验，随后通过 `publish_components` 事务写入 `published`。前端读取默认使用 `published` 数据集，`prototype` 数据不再参与正式读取。正式数据由部署入口按用户和视角授权，`viewpoint.value` 仅参与查询范围匹配。
