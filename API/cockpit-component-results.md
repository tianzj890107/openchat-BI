# Cockpit AI 卡片读取接口

**POST `/api/cockpit/ai-components/query`**，请求体为 `application/json`。四类组件共用此路由。服务端按组件类型、实例 ID、放置路径、筛选、视角值和节点 ID 读取已发布结果。筛选项顺序可以变化，放置路径的顺序表示嵌套层级。展示用的 `description`、`viewpoint.label` 和 `node.nodeName` 可以随原型文案调整。

```json
{
  "componentType": "ai-summary-card",
  "componentId": "ai-summary-card-a5ds22n1",
  "embedPath": [],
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

横向风险分析卡 `ai-risk-analysis-cards` 须带上 `node.nodeId`。例如商机为 `2109840325158682625`，订单为 `2109840573998350338`，交付为 `2109840696539136002`。

| HTTP 状态 | 返回 |
| --- | --- |
| 200 | `success: true`、`message: "ok"`、`data`。三类卡片组使用 `data.items`，总结卡使用 `data.title`、`data.content`，战略客户样例还含 `data.datasets`。沿用出参定义的业务码，战略客户为 `0`，其余样例为 `200`。 |
| 404 | `success: false`、`code: 404`、`data: null`，当前范围暂无结果。 |
| 422 | `success: false`、`code: 422`、`data: null`，`message` 指出入参问题。 |
| 503 | `success: false`、`code: 503`、`data: null`，当前环境卡片结果存储暂不可用。 |

## 原型联调

1. 为联调服务配置现有会话 PostgreSQL（`CONVERSATION_PG_*` 或环境已有的会话配置），确保会话使用的 schema 已存在。
2. 在同一套环境配置下从仓库根目录运行 `python -m scripts.seed_cockpit_component_results`，将原型样例写入独立结果表 `bi_agent_cockpit_component_results`。样例写入 `prototype` 数据集，脚本可以重复运行。
3. 以 `COCKPIT_COMPONENT_DATASET=prototype` 启动联调服务。[联调样例](fixtures/cockpit-component-prototype.json)中每个 `requests[].request` 都可以发送到此接口。其 `payload` 对应 `payloads` 下的预期业务码和 `data`。

20 组请求覆盖总裁和产品部视角，包含首页风险、增长与转化的总结和洞察、销售额／出货量问题概况、战略客户以及商机／订单／交付风险。增长总结按 V6.1 原型补齐。总裁商机请求按同视角订单卡的放置路径与商机节点 ID 补齐。重点客户、无商机、产品平均售价月度趋势等截图条目仍需前端提供组件标识及放置路径。

后续夜间分析可调用内部的 `publish_components`，按 `published` 数据集写入同一张表。读取服务启用 `COCKPIT_COMPONENT_DATASET=published` 后按相同契约查询正式结果。正式数据由部署入口按用户和视角授权，`viewpoint.value` 仅参与查询范围匹配。两套数据集相互隔离，查询全程只读。
