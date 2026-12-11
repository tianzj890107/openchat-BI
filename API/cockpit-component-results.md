# Cockpit AI 卡片读取接口

四类 AI 卡片和独立明细表共用一个 POST 接口，请求体为 `application/json`。

| 调用环境 | 请求路径 |
| --- | --- |
| PDT 前端经网关调用 | `/api/ontology-agentic-analytics/api/cockpit/ai-components/query` |
| 本地直连分析服务 | `/api/cockpit/ai-components/query` |

PDT 完整地址为 `http://pdt-dev.eimos.com/api/ontology-agentic-analytics/api/cockpit/ai-components/query`。前端和分析服务共用 PDT 域名，网关按 `/api/ontology-agentic-analytics` 把请求转发给分析服务。

- `cardId` 唯一标识业务卡片或独立明细表，例如 `growth-summary`。总裁和产品部的同一业务卡共用一个 ID。
- `filters` 和 `viewpoint.value` 确定数据范围。筛选项可以换序，`viewpoint.label` 可用于展示。
- 服务端按这三项查找已发布结果。后端发布时配置组件类型和出参结构。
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

商机、订单、交付分别查询 `opportunity-analysis`、`order-analysis`、`delivery-analysis`。页面换位置后可以继续使用同一个业务卡片 ID。

战略客户、重点客户、无商机和 TOP5 订单明细随对应总结卡一起返回，前端从 `data.datasets.table` 取表。同一页面上的商机转化风险明细表和商机流失风险明细表各自传自己的 `cardId`，从 `data.slots.tableFields` 和 `data.rows` 取表。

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
3. 按常规方式启动联调服务。程序内的 `READ_DATASET` 固定为 `prototype`。[联调样例](fixtures/cockpit-component-prototype.json)中每个 `requests[].request` 都可以发送到此接口。其 `payload` 对应 `payloads` 下的预期响应数据。

| 卡片 | 联调 `cardId` |
| --- | --- |
| 首页五类风险 | `overview-risks` |
| 增长风险总结 | `growth-summary` |
| 转化风险总结 | `conversion-summary` |
| 销售额／出货量问题概况 | `sales-shipment-summary` |
| 战略客户总结 | `strategic-customers-summary` |
| 重点客户总结 | `key-customers-summary` |
| 无商机客户总结 | `no-opportunity-summary` |
| 产品平均售价月度趋势 | `average-price-trend` |
| 红区订单产品平均售价月度趋势 | `red-zone-average-price-trend` |
| 大客户销售额增长与价格趋势 | `key-customer-sales-price-trend` |
| 产品结构变化 | `product-mix-summary` |
| 客户结构变化 | `customer-mix-summary` |
| 区域结构／销售部结构变化 | `regional-sales-mix-summary` |
| 计划偏差分析（金额折线图） | `order-cancellation-change-trend` |
| 预测偏差分析（电量透视表） | `plan-deviation-summary` |
| 产能偏差分析 | `capacity-deviation-summary` |
| 生产偏差分析 | `production-deviation-summary` |
| TOP5 订单明细总结 | `top5-pending-orders-summary` |
| 商机转化风险明细表 | `opportunity-conversion-details` |
| 商机流失风险明细表 | `opportunity-loss-details` |
| 增长风险洞察 | `growth-insight` |
| 转化风险洞察 | `conversion-insight` |
| 商机风险分析 | `opportunity-analysis` |
| 订单风险分析 | `order-analysis` |
| 交付风险分析 | `delivery-analysis` |

联调数据覆盖 25 个 ID、两种视角，共 50 组请求。总裁视角参考《V6.1-储能经营360-总裁视角-一阶段-20261209(2)》，产品部视角参考《V1.1-储能经营360-产品部视角-一阶段-20261209(2)》。

运行 `python -m scripts.build_cockpit_prototype_fixture --check` 可用本地《AI组件出入参定义》校验 50 组入参与出参结构。生成器从[完整原型样例](fixtures/cockpit-component-prototype.json)取出参文案和明细，文档里的表格摘录用于说明字段。新增或调整联调卡片时，在完整原型样例中同步相应的视角、文案和数据。校验有错时，`--write` 和 `--out` 均停止输出。

### 计划偏差金额折线图

收入确认风险下方的计划偏差分析沿用 `dataConfig.cardId: "order-cancellation-change-trend"`。总裁和产品部用现有年度筛选及 `viewpoint` 区分数据。AI 总结卡在 `baseConfig.aiFeedTargets[].targetComponentId` 填写目标折线图 ID，接口原稿记录的目标为 `line-wztfwwhu`。目标图使用 `type: "line"` 和 `dataConfig.sourceType: "inject"`。接口输出 `data.datasets.line`，以以下槽位绑定 `rows`。

| 槽位 | `identifierCode` 和行字段 | 单位 |
| --- | --- | --- |
| `slots.categoryAxis` | `月份` | 月 |
| `slots.valueAxis` 第一条 | `计划内减量` | 亿元 |
| `slots.valueAxis` 第二条 | `计划外增量` | 亿元 |

每个视角覆盖 1 至 10 月。金额单元格包含数值 `value`、单位 `unit` 和显示值 `formatValue`。计划内减量按金额大小绘制，总结来自对应视角的原型。电量预测偏差透视表继续通过 `plan-deviation-summary` 读取。收入确认风险的独立明细表需要补齐接口样例。

### 夜间卡片生成和写库

作业按视角和日期区间消费一份业务证据快照。当前从本地的总裁／产品部本体工作簿及两份 V1.6 需求说明书加载定义。指标或明细快照由业务取数侧准备，生成任务与结果库连接各自独立。

| V1.6 场景 | 首批发布项 |
| --- | --- |
| HOME-01 增长风险 | `growth-summary`、`growth-insight` |
| DEL-02 收入确认 | `order-cancellation-change-trend`，以及待前端配置的 `revenue-confirmation-summary` |

收入确认总结随 `data.datasets.table` 返回按滞留天数降序的未按计划出货 TOP10。统计全量未按计划出货订单及影响金额，明细只截取展示所需的前十项。金额计划偏差以月、型号和客户为粒度计算，月内的正负差额分别累加。计划偏差率的等级边界在本体中仍待确认，折线展示金额事实。

首页风险组与交付风险组分别依赖 HOME-02 和 DEL-01 的证据，首批优先发布可以完整生成的独立组件。V1.6 与现有接口的对应关系见 `bi_agent/cockpit/component_workbooks.py`。

#### 业务证据快照

- 根字段为 `source_revision`、`viewpoint`、`filters`、`as_of`、`captured_at`，以及至少一个业务场景。
  `filters` 沿用查询请求，必传一条日期区间，额外组织等筛选应与证据范围一致。
  `as_of` 为业务观察日，`captured_at` 为带时区的取数时间，后者用于避免迟到的旧批次覆盖新结果。
- `growth` 提供 `forecast_gwh`、`annual_target_gwh`，可附 `observations`。
  每条观察含唯一 `id`、`dimension`（`market`、`customer`、`opportunity`、`launch`）、`label`、`value`、`unit`，以及业务证据支持的可选 `candidate_causes`。
  Agent 只可引用输入中的证据和候选原因。选中的原因标为待核查，正式置信度算法确认前显示待评估。
- `delivery` 提供同期累计 `sales_yuan`、按订单主键去重的 `unshipped_orders` 和按月份、型号、客户归集的 `plan`。
  订单提供 `order_id`、`customer`、`name`、`region`、`department`、`application`、`product_type`、`model`、`planned_mwh`、`planned_date`、`pending_yuan`、`salesperson`。
  计划记录提供 `month`（`YYYY-MM`）、`model`、`customer`、`actual_yuan`、`target_yuan`。
  月份须覆盖筛选范围截至观察日的全部月份。有证据的零值可以传 0，未完成取数的场景应视为作业失败。

```bash
# 生成预览，适合对接取数样例
python -m scripts.publish_cockpit_components --evidence /path/to/evidence.json

# 定时作业使用已有会话数据库配置；可选传入批准使用的分析模型键
python -m scripts.publish_cockpit_components --evidence /path/to/evidence.json --publish

# 隔离联调可选用本地结果库，DSN 放在访问受限的文件中
python -m scripts.publish_cockpit_components --evidence /path/to/evidence.json --publish --result-dsn-file /path/to/test.dsn
```

可用 `--workbook-dir` 指定四份输入工作簿的位置，`--model` 接入已有分析模型，对增长证据及候选根因排序筛选。发布前先完成整份快照的生成和校验，随后通过 `publish_components` 事务写入 `published`。前端当前继续查询 `prototype`，已生成结果需完成验收后再切正式读数据集。正式数据由部署入口按用户和视角授权，`viewpoint.value` 仅参与查询范围匹配。
