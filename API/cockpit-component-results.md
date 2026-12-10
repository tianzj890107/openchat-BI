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
| 200 | `0` | 成功 | `success: true`、`message: "ok"`、`data`。三类卡片组使用 `data.items`，总结卡使用 `data.title`、`data.content`，战略客户样例还含 `data.datasets`。 |
| 200 | `10003` | 无结果 | `success: false`、`data: null`，当前卡片及筛选范围暂无已发布结果（空态，不是接口故障）。 |
| 422 | `10001` | 参数错误 | `success: false`、`data: null`，`message` 指出入参问题。 |
| 503 | `10005` | 数据集未启用 | 当前部署未配置卡片结果读取。 |
| 503 | `10006` | 存储不可用 | 卡片结果库连接失败或查询异常。 |
| 403 | `10002` | 无权限 | 预留，当前由部署入口鉴权。 |

**业务码约定**：HTTP 状态描述传输层，前端一律以响应体的 `success` 与 `code` 为准。
`code` 为 0 才是成功；`10003` 是“查询成功但没有数据”，不得按接口故障处理；`5xx` 与 `10005/10006`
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
| 订单取消与变更电量占比月度趋势 | `order-cancellation-change-trend` |
| 计划偏差分析 | `plan-deviation-summary` |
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

联调数据覆盖 25 个 ID、两种视角，共 50 组请求。总结卡样例涵盖图表数据、透视表和带弹窗列定义的客户明细。已有样例 ID 继续使用，新增 ID 供本轮联调，待前后端在共享文档确认。

收入确认风险的独立明细表需要补齐接口样例。TOP5 订单明细和商机流失表的产品部请求在设计稿里沿用了总裁视角值，联调样例按章节标题使用产品部视角。总裁商机采用设计稿中完整的出参样例。若联调环境已有旧数据，可读取同 ID 同范围的已存结果。重新导入可获得新增场景和新版出参。

后续夜间分析可调用内部的 `publish_components`，按 `published` 数据集写入同一张表。届时可将程序里的 `READ_DATASET` 改为 `published`，按相同契约查询正式结果。正式数据由部署入口按用户和视角授权，`viewpoint.value` 仅参与查询范围匹配。两套数据集相互隔离，查询全程只读。
