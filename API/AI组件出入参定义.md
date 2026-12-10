# AI组件出入参定义

总裁视角：[http://pdt-dev.eimos.com/dashboard/release/2127598330674642946?pure=true](http://pdt-dev.eimos.com/dashboard/release/2127598330674642946?pure=true)

产品部视角：[http://pdt-dev.eimos.com/dashboard/release/2127642876896837633?pure=true](http://pdt-dev.eimos.com/dashboard/release/2127642876896837633?pure=true)

## 分析服务接口

PDT 前端调用 `POST /api/ontology-agentic-analytics/api/cockpit/ai-components/query`，请求体为 `application/json`。

PDT 完整地址为 `http://pdt-dev.eimos.com/api/ontology-agentic-analytics/api/cockpit/ai-components/query`。

`cardId` 是必填的业务卡片 ID。总裁和产品部的同一业务卡使用同一个 `cardId`，筛选范围和视角由 `filters` 和 `viewpoint` 指定。`componentType` 和 `node` 可用于前端展示。 `componentId` 和 `embedPath` 在示例中以注释保留原值，方便对照旧配置。

战略客户、重点客户、无商机和 TOP5 订单明细随对应总结卡返回，表在 `data.datasets.table`。第 3.1、3.2 节的商机转化风险明细表和商机流失风险明细表各自传自己的 `cardId`。

## 1.AI风险卡片组- 5 类风险卡片

位置：经营看板--基于经营偏差，重点关注 5 类风险

示图：![image.png](https://alidocs.oss-cn-zhangjiakou.aliyuncs.com/res/eonavxLD0jYNjqXx/img/07e8facb-bc5a-4c74-a5fc-c26d012c0f93.png)

入参-总裁视角：

```plaintext
{
  "cardId": "overview-risks",
  "componentType": "ai-risk-cards", // 组件类型，决定出参 schema
  // "componentId": "ai-risk-cards-x55tkj2z", // 组件实例 id（同模版内可能重复，需配合放置路径）
  // "embedPath": [ // 组件放置路径；主画布为空数组 []
  //   {
  //     "containerId": "tab-container-zm9eyxne", // Tab 容器 id
  //     "kind": "tab", // 嵌套类型：tab
  //     "tabId": "tab-bc6wp3k2", // 当前 Tab（经营看板）
  //     "templateId": "2127598330674642947" // Tab 内挂载的模版 id
  //   }
  // ],
  "filters": [
    {
      "identifierCode": "YWLN_D044", // 年度维度编码
      "operator": {
        "code": "BETWEEN", // 区间
        "type": "DATE" // 日期
      },
      "value": ["2025-01-01", "2025-12-31"], // 2025 全年（页面当前默认年度）
      "valueType": "ABSOLUTE" // 绝对日期
    }
  ],
  "viewpoint": {
    "label": "总裁视角", // 视角展示名
    "value": "总裁视角" // 先与 label 同值
  }
}
```

出参：

```plaintext
{
  "success": true, // 是否成功
  "code": 200, // 业务码，成功一般为 200
  "message": "ok", // 提示文案；失败时写原因
  "data": {
    "items": [ // 风险卡列表，张数由 AI 决定
      {
        "id": "growth", // 稳定 key
        "title": "增长风险", // 卡标题；待开发可写成「盈利风险（待开发）」
        "formattedValue": "87.8", // 大字主值（含小数位）；待开发可用 "--"；不用 value
        "unit": "%", // 单位：% / 天 / 亿元
        "metricLabel": "有效商机覆盖率", // 主值下指标名
        "note": "有效商机预测 **79.9GWh**，覆盖年度目标 **87.8%**。建议值 **120%**。", // 说明；数字 **加粗**
        "footerLinkLabel": "查看风险分析", // 底部链接；不传则不显示
        "targetUrl": "/dashboard/release/2127702380372000769?pure=true" // 跳转地址
      },
      {
        "id": "conversion", // 稳定 key
        "title": "转化风险", // 卡标题
        "formattedValue": "96", // 大字主值
        "unit": "天", // 单位
        "metricLabel": "平均转化周期", // 主值下指标名
        "note": "环比增加 **9.1%**；商机获取严重超期 **5.0GWh**。", // 说明；数字 **加粗**
        "footerLinkLabel": "查看风险分析", // 底部链接
        "targetUrl": "/dashboard/release/2127702524114993154?pure=true" // 跳转地址
      },
      {
        "id": "profit", // 稳定 key
        "title": "盈利风险（待开发）", // 待开发写进 title
        "formattedValue": "--", // 无数据占位
        "unit": "%", // 单位
        "metricLabel": "毛利率连续下降", // 主值下指标名
        "note": "8—10月毛利率 --%→--%→--%；红区报价占比 --%，环比上升 --个百分点。" // 说明；无底部链接
      },
      {
        "id": "fulfillment", // 稳定 key
        "title": "履约风险（待开发）", // 待开发写进 title
        "formattedValue": "--", // 无数据占位
        "unit": "%", // 单位
        "metricLabel": "发货计划达成率", // 主值下指标名
        "note": "建议值：--%；10月计划外发货占比 --%（建议值：--%）。" // 说明；无底部链接
      },
      {
        "id": "cash", // 稳定 key
        "title": "现金风险（待开发）", // 待开发写进 title
        "formattedValue": "--", // 无数据占位
        "unit": "亿元", // 单位
        "metricLabel": "应收账款金额", // 主值下指标名
        "note": "环比增加 --%，已逾期未核销占比 --%。" // 说明；无底部链接
      }
    ]
  }
}
```

入参-产品部视角：

```plaintext
{
  "cardId": "overview-risks",
  "componentType": "ai-risk-cards", // 组件类型，决定出参 schema
  // "componentId": "ai-risk-cards-tqr85e6x", // 组件实例 id（同模版内可能重复，需配合放置路径）
  // "embedPath": [ // 组件放置路径；主画布为空数组 []
  //   {
  //     "containerId": "tab-container-zm9eyxne", // Tab 容器 id
  //     "kind": "tab", // 嵌套类型：tab
  //     "tabId": "tab-bc6wp3k2", // 当前 Tab（经营看板）
  //     "templateId": "2127642876896837634" // Tab 内挂载的模版 id
  //   }
  // ],
  "filters": [
    {
      "identifierCode": "YWLN_D044", // 年度维度编码
      "operator": {
        "code": "BETWEEN", // 区间
        "type": "DATE" // 日期
      },
      "value": ["2025-01-01", "2025-12-31"], // 2025 全年（页面当前默认年度）
      "valueType": "ABSOLUTE" // 绝对日期
    }
  ],
  "viewpoint": {
    "label": "产品部视角", // 视角展示名
    "value": "产品部视角" // 先与 label 同值
  }
}
```

## 2.AI总结卡片- AI分析文案

### 2.1增长风险

位置：经营看板--基于经营偏差，重点关注 5 类风险--增长风险--跳转到分析详情--AI分析

示图：![image.png](https://alidocs.oss-cn-zhangjiakou.aliyuncs.com/res/eonavxLD0jYNjqXx/img/cb21be73-2c5e-47ae-a9f8-029344e891f1.png)

入参（总裁视角和产品部视角只有viewpoint不一样）：

```plaintext
{
  "cardId": "growth-summary",
  "componentType": "ai-summary-card", // 组件类型，出参为 title + content
  // "componentId": "ai-summary-card-a5ds22n1", // 组件实例 id
  // "embedPath": [], // 组件放置路径；该发布看板顶层为空数组 []
  "filters": [
    {
      "identifierCode": "YWLN_D044", // 年度维度编码
      "operator": {
        "code": "BETWEEN", // 区间
        "type": "DATE" // 日期
      },
      "value": ["2025-01-01", "2025-12-31"], // 2025 全年
      "valueType": "ABSOLUTE" // 绝对日期
    }
  ],
  "viewpoint": {
    "label": "总裁视角", // 视角展示名
    "value": "总裁视角" // 先与 label 同值
  }
}
```

出参：

```plaintext
{
  "success": true, // 是否成功
  "code": 200, // 成功码
  "message": "ok", // 提示文案
  "data": {
    "title": "AI 分析 · 平均转化周期", // 橙星旁标题；不传则前端显示「AI 分析」
    "content": "【商机获取】超期未完成 **2.95** GWh，其中 **1.23** GWh 严重超期。【技术交流】超期未完成 **2.53** GWh。【报价】**1.38** GWh 的报价周期超过 7 天。【方案推动】超期未完成 **2.38** GWh。【投标】按项目数计算的中标率由上期 **60.0%** 降至 **49.0%**（24/49 项），低于目标 **80.0%** 共 **31.0** 个百分点；丢标 **1.01** GWh，弃标 **0.27** GWh。【合同签订】未签合同 **0.71** GWh，重点跟踪签约周期超过上期基数的项目；已签合同满 30 天仍未形成正式订单 **3** 份，涉及 **0.12** GWh／**0.43** 亿元，平均停留 **37.0** 天。"
    // content：一整段字符串；关键数字 **加粗**；换行写 \n，不要拆成数组
  }
}
```

### 2.2转化风险

位置：经营看板--基于经营偏差，重点关注 5 类风险--转化风险--跳转到分析详情--AI分析

示图：![image.png](https://alidocs.oss-cn-zhangjiakou.aliyuncs.com/res/eonavxLD0jYNjqXx/img/9ea7e774-a3f0-4347-864e-72ece259c89a.png)

入参（总裁视角和产品部视角只有viewpoint不一样）：

```plaintext
{
  "cardId": "conversion-summary",
  "componentType": "ai-summary-card", // 组件类型，出参为 title + content
  // "componentId": "ai-summary-card-bw9vmeqd", // 组件实例 id
  // "embedPath": [], // 组件放置路径；该发布看板顶层为空数组 []
  "filters": [
    {
      "identifierCode": "YWLN_D044", // 年度维度编码
      "operator": {
        "code": "BETWEEN", // 区间
        "type": "DATE" // 日期
      },
      "value": ["2025-01-01", "2025-12-31"], // 2025 全年
      "valueType": "ABSOLUTE" // 绝对日期
    }
  ],
  "viewpoint": {
    "label": "总裁视角", // 视角展示名
    "value": "总裁视角" // 先与 label 同值
  }
}
```

出参：

```plaintext
{
  "success": true, // 是否成功
  "code": 200, // 成功码
  "message": "ok", // 提示文案
  "data": {
    "title": "AI 分析 · 平均转化周期", // 橙星旁标题；不传则前端显示「AI 分析」
    "content": "【商机获取】超期未完成 **2.95** GWh，其中 **1.23** GWh 严重超期。【技术交流】超期未完成 **2.53** GWh。【报价】**1.38** GWh 的报价周期超过 7 天。【方案推动】超期未完成 **2.38** GWh。【投标】按项目数计算的中标率由上期 **60.0%** 降至 **49.0%**（24/49 项），低于目标 **80.0%** 共 **31.0** 个百分点；丢标 **1.01** GWh，弃标 **0.27** GWh。【合同签订】未签合同 **0.71** GWh，重点跟踪签约周期超过上期基数的项目；已签合同满 30 天仍未形成正式订单 **3** 份，涉及 **0.12** GWh／**0.43** 亿元，平均停留 **37.0** 天。"
    // content：一整段字符串；关键数字 **加粗**；换行写 \n，不要拆成数组
  }
}
```

### 2.3销售额/出货量问题概况

位置：穿透式问题分析-销售额/出货量问题概况

示图：

![image.png](https://alidocs.oss-cn-zhangjiakou.aliyuncs.com/res/eonavxLD0jYNjqXx/img/3d46ec1a-de73-4180-88ec-5cdeaded5f6f.png)

入参-总裁视角：

```plaintext
{
  "cardId": "sales-shipment-summary",
  "componentType": "ai-summary-card", // 组件类型，出参为 title + content
  // "componentId": "ai-summary-card-tv3x81b4", // 组件实例 id
  // "embedPath": [ // 组件放置路径；主画布为空数组 []
  //   {
  //     "containerId": "tab-container-zm9eyxne", // Tab 容器 id
  //     "kind": "tab", // 嵌套类型：tab
  //     "tabId": "tab-1suxx5hd", // 当前 Tab（穿透式问题分析）
  //     "templateId": "2127598330674642949" // Tab 内挂载的模版 id（总裁视角）
  //   }
  // ],
  "filters": [
    {
      "identifierCode": "YWLN_D044", // 年度维度编码
      "operator": {
        "code": "BETWEEN", // 区间
        "type": "DATE" // 日期
      },
      "value": ["2025-01-01", "2025-12-31"], // 2025 全年
      "valueType": "ABSOLUTE" // 绝对日期
    }
  ],
  "viewpoint": {
    "label": "总裁视角", // 视角展示名
    "value": "总裁视角" // 先与 label 同值
  }
}
```

出参：

```plaintext
{
  "success": true, // 是否成功
  "code": 200, // 成功码
  "message": "ok", // 提示文案
  "data": {
    "title": "AI 总结", // 橙星旁标题；不传则前端显示「AI 分析」
    "content": "【商机】销售额缺口 **127.6** 亿元，出货缺口 **36.4** GWh；商机预测 **79.9** GWh，仅覆盖年度目标 **87.8%**（建议值：120%）；商机转化订单平均周期 **97** 天。\n【订单】平均售价呈波动下降趋势，其中红区订单产品平均售价也环比下降 **2.1%**；10 月发货集中于电芯，PACK 占比回落。\n【交付】1–10 月实际订单电量比销售预测少 **12.4** GWh；**8.4** 亿元待确认（模拟）。"
    // content：一整段字符串；关键数字 **加粗**；换行写 \n，不要拆成数组
  }
}
```

入参-产品部视角：

```plaintext
{
  "cardId": "sales-shipment-summary",
  "componentType": "ai-summary-card", // 组件类型，出参为 title + content
  // "componentId": "ai-summary-card-dmhelswb", // 组件实例 id
  // "embedPath": [ // 组件放置路径；主画布为空数组 []
  //   {
  //     "containerId": "tab-container-zm9eyxne", // Tab 容器 id
  //     "kind": "tab", // 嵌套类型：tab
  //     "tabId": "tab-1suxx5hd", // 当前 Tab（穿透式问题分析）
  //     "templateId": "2127642876896837635" // Tab 内挂载的模版 id
  //   }
  // ],
  "filters": [
    {
      "identifierCode": "YWLN_D044", // 年度维度编码
      "operator": {
        "code": "BETWEEN", // 区间
        "type": "DATE" // 日期
      },
      "value": ["2025-01-01", "2025-12-31"], // 2025 全年
      "valueType": "ABSOLUTE" // 绝对日期
    }
  ],
  "viewpoint": {
    "label": "产品部视角", // 视角展示名
    "value": "产品部视角" // 先与 label 同值
  }
}
```

### 2.4战略客户

位置：穿透式分析-商机节点-商机覆盖风险-战略客户

示图：

![image.png](https://alidocs.oss-cn-zhangjiakou.aliyuncs.com/res/eonavxLD0jYNjqXx/img/e606fcb3-c2f9-4f53-ad49-052a39842e8b.png)

入参-总裁视角：

```plaintext
{
  "cardId": "strategic-customers-summary",
  "componentType": "ai-summary-card", // 组件类型，决定出参 schema
  // "componentId": "ai-summary-card-w2rksrk1", // 战略客户页 AI 总结卡片实例 id
  // "embedPath": [ // 相对储小策主画布；线上 inject 实测
  //   {
  //     "containerId": "tab-container-zm9eyxne", // 储小策顶层 Tab
  //     "kind": "tab",
  //     "tabId": "tab-1suxx5hd", // 「穿透式问题分析」
  //     "templateId": "2127598330674642949" // 穿透式问题分析-总裁视角
  //   },
  //   {
  //     "containerId": "ai-risk-analysis-cards-1a6ugwos", // 风险分析卡片自身作为明细宿主
  //     "kind": "template",
  //     "templateId": "2127294298512916481" // 商机覆盖风险页（点「商机覆盖风险」展开后挂载）
  //   },
  //   {
  //     "containerId": "tab-container-xd4h0sn6", // 覆盖风险页内客户分级 Tab
  //     "kind": "tab",
  //     "tabId": "tab-0b2kje47", // 「战略客户」
  //     "templateId": "2127654774954491905" // 战略客户明细页
  //   }
  // ],
  "filters": [
    {
      "identifierCode": "YWLN_D044", // 年度维度编码
      "operator": {
        "code": "BETWEEN", // 区间
        "type": "DATE" // 日期
      },
      "value": ["2026-01-01", "2026-12-31"], // 2026 全年
      "valueType": "ABSOLUTE" // 绝对日期
    }
  ],
  "viewpoint": {
    "label": "总裁视角", // 当前页头展示的视角
    "value": "总裁视角"
  }
}
```

出参：

```plaintext
{
  "success": true, // 调用是否成功
  "code": 200, // 业务码，200 表示成功
  "message": "ok", // 提示文案
  "data": {
    "title": "AI 总结", // 卡片标题
    "content": "当前筛选共 **20** 家客户，目标 **15.00 GWh**，商机预测 **8.27 GWh**，覆盖率 **55.1%**。预测缺口 **6.73 GWh**。\n**7** 家尚无商机。缺口优先关注 S8 (0.80 GWh)、S20 (0.70 GWh)、S15 (0.60 GWh)。未签单商机预测合计 **5.30 GWh**，可逐项确认投标和签约节点。", // Markdown 总结正文
    "datasets": { // 按目标组件 type 分发；本页填 table-i9qdqx0w
      "table": {
        "slots": {
          "tableFields": [ // 主表列槽位
            { "identifierCode": "客户", "label": "客户" }, // identifierCode作为rows项的key，label是表头显示名称
            { "identifierCode": "客户分级", "label": "客户分级" },
            { "identifierCode": "规划目标", "label": "规划目标" },
            { "identifierCode": "已签单商机预测 (GWh／亿元)", "label": "已签单商机预测 (GWh／亿元)" },
            { "identifierCode": "未签单商机预测 (GWh／亿元)", "label": "未签单商机预测 (GWh／亿元)" },
            { "identifierCode": "商机预测合计", "label": "商机预测合计" },
            { "identifierCode": "目标差距", "label": "目标差距" },
            { "identifierCode": "覆盖率 (已签／未签／总)", "label": "覆盖率 (已签／未签／总)" },
            { "identifierCode": "已下单", "label": "已下单" },
            { "identifierCode": "订单缺口", "label": "订单缺口" },
            { "identifierCode": "销售代表", "label": "销售代表" },
            { "identifierCode": "风险提示", "label": "风险提示" }
          ]
        },
        "children": { // 子项表（「查看商机」弹窗）列定义；整页一份，不塞进每一行
          "slots": {
            "tableFields": [ // 弹窗表列槽位；目标看板自身不配列，靠这里灌入
              { "identifierCode": "商机 ID", "label": "商机 ID" },
              { "identifierCode": "客户", "label": "客户" },
              { "identifierCode": "项目名称", "label": "项目名称" },
              { "identifierCode": "所属销售中心", "label": "所属销售中心" },
              { "identifierCode": "产品类型", "label": "产品类型" },
              { "identifierCode": "电芯型号", "label": "电芯型号" },
              { "identifierCode": "电量", "label": "电量" },
              { "identifierCode": "预测金额", "label": "预测金额" },
              { "identifierCode": "所处阶段", "label": "所处阶段" },
              { "identifierCode": "销售代表", "label": "销售代表" }
            ]
          }
        },
        "rows": [ // 共 20 行；下面只展开 S1
          {
            "客户": "S1",
            "客户分级": "战略客户",
            "规划目标": "1.2GWh",
            "已签单商机预测 (GWh／亿元)": "0.6／2.1",
            "未签单商机预测 (GWh／亿元)": "0.45／1.58",
            "商机预测合计": "1.05GWh",
            "目标差距": "-0.15GWh",
            "覆盖率 (已签／未签／总)": "50.0%／37.5%／87.5%",
            "已下单": "0.5GWh",
            "订单缺口": "0.1GWh",
            "销售代表": "李强",
            "风险提示": "商机未进入投标",
            "商机列表": [ // 当前行子项数据；点击时与 children.slots 拼成弹窗表
              {
                "商机 ID": "SJ-S1-01",
                "客户": "S1",
                "项目名称": "整站储能PACK项目",
                "所属销售中心": "集成商二部",
                "产品类型": "PACK",
                "电芯型号": "MB31",
                "电量": "0.20GWh",
                "预测金额": "7,110万元",
                "所处阶段": "P0 商机获取",
                "销售代表": "李强"
              },
              {
                "商机 ID": "SJ-S1-02",
                "客户": "S1",
                "项目名称": "电力储能电芯项目",
                "所属销售中心": "集成商三部",
                "产品类型": "电芯",
                "电芯型号": "LF280K",
                "电量": "0.15GWh",
                "预测金额": "5,214万元",
                "所处阶段": "P1 技术交流",
                "销售代表": "李强"
              },
              {
                "商机 ID": "SJ-S1-03",
                "客户": "S1",
                "项目名称": "工商业储能配套项目",
                "所属销售中心": "集成商四部",
                "产品类型": "PACK",
                "电芯型号": "MB56",
                "电量": "0.10GWh",
                "预测金额": "3,476万元",
                "所处阶段": "P2 方案推动",
                "销售代表": "李强"
              }
            ]
          }
          // … S2–S20
        ]
      }
    }
  }
}
```

入参-产品部视角：

```plaintext
{
  "cardId": "strategic-customers-summary",
  "componentType": "ai-summary-card", // 组件类型，决定出参 schema
  // "componentId": "ai-summary-card-w2rksrk1", // 战略客户页 AI 总结卡片实例 id
  // "embedPath": [ // 相对储小策(产品部)主画布；线上 inject 实测
  //   {
  //     "containerId": "tab-container-zm9eyxne", // 顶层 Tab
  //     "kind": "tab",
  //     "tabId": "tab-1suxx5hd", // 「穿透式问题分析」
  //     "templateId": "2127642876896837635" // 穿透式问题分析-产品部视角
  //   },
  //   {
  //     "containerId": "ai-risk-analysis-cards-kvlojaq0", // 风险分析卡片作为明细宿主
  //     "kind": "template",
  //     "templateId": "2127294298512916481" // 商机覆盖风险页
  //   },
  //   {
  //     "containerId": "tab-container-xd4h0sn6", // 覆盖风险页内客户分级 Tab
  //     "kind": "tab",
  //     "tabId": "tab-0b2kje47", // 「战略客户」
  //     "templateId": "2127654774954491905" // 战略客户明细页
  //   }
  // ],
  "filters": [
    {
      "identifierCode": "YWLN_D044", // 年度维度编码
      "operator": {
        "code": "BETWEEN", // 区间
        "type": "DATE" // 日期
      },
      "value": ["2026-01-01", "2026-12-31"], // 2026 全年
      "valueType": "ABSOLUTE" // 绝对日期
    }
  ],
  "viewpoint": {
    "label": "产品部视角", // 页头视角
    "value": "产品部视角"
  }
}
```

### 2.5重点客户

位置：穿透式分析-商机节点-商机覆盖风险-重点客户

示图：

![image.png](https://alidocs.oss-cn-zhangjiakou.aliyuncs.com/res/eonavxLD0jYNjqXx/img/12447b74-3209-4c83-8b56-465dbd53f842.png)

入参-总裁视角：

```plaintext
{
  "cardId": "key-customers-summary",
  "componentType": "ai-summary-card", // 组件类型，决定出参 schema
  // "componentId": "ai-summary-card-w2rksrk1", // 明细页 AI 总结卡片实例 id（与战略客户同构）
  // "embedPath": [ // 相对储小策主画布；线上 inject 实测三段
  //   {
  //     "containerId": "tab-container-zm9eyxne", // 储小策顶层 Tab
  //     "kind": "tab",
  //     "tabId": "tab-1suxx5hd", // 「穿透式问题分析」
  //     "templateId": "2127598330674642949" // 穿透式问题分析-总裁视角
  //   },
  //   {
  //     "containerId": "ai-risk-analysis-cards-1a6ugwos", // 风险分析卡片自身作为明细宿主
  //     "kind": "template",
  //     "templateId": "2127294298512916481" // 商机覆盖风险页
  //   },
  //   {
  //     "containerId": "tab-container-xd4h0sn6", // 覆盖风险页内客户分级 Tab
  //     "kind": "tab",
  //     "tabId": "tab-hmqc4go9", // 「重点客户」
  //     "templateId": "2127655474614730754" // 重点客户明细页
  //   }
  // ],
  "filters": [
    {
      "identifierCode": "YWLN_D044", // 年度维度编码
      "operator": { "code": "BETWEEN", "type": "DATE" },
      "value": ["2026-01-01", "2026-12-31"],
      "valueType": "ABSOLUTE"
    }
  ],
  "viewpoint": {
    "label": "总裁视角",
    "value": "总裁视角"
  }
}
```

出参：

```plaintext
{
  "success": true, // 调用是否成功
  "code": 200, // 业务码，200 表示成功
  "message": "ok", // 提示文案
  "data": {
    "title": "AI 总结", // 卡片标题
    "content": "当前筛选共 **10** 家客户，目标 **3.5 GWh**，商机预测 **1.72 GWh**，覆盖率 **49.1%**。预测缺口 **1.78 GWh**。\n全部客户均有商机但尚未进入投标。缺口优先关注 K5 (0.24 GWh)、K8 (0.22 GWh)、K2 (0.2 GWh)。未签单商机预测合计 **1.07 GWh**，可逐项确认投标和签约节点。", // Markdown 总结正文
    "datasets": { // 按目标组件 type 分发；本页填 table-i9qdqx0w
      "table": {
        "slots": {
          "tableFields": [ // 主表列槽位
            { "identifierCode": "客户", "label": "客户" }, // identifierCode作为rows项的key，label是表头显示名称
            { "identifierCode": "客户分级", "label": "客户分级" },
            { "identifierCode": "规划目标", "label": "规划目标" },
            { "identifierCode": "已签单商机预测 (GWh／亿元)", "label": "已签单商机预测 (GWh／亿元)" },
            { "identifierCode": "未签单商机预测 (GWh／亿元)", "label": "未签单商机预测 (GWh／亿元)" },
            { "identifierCode": "商机预测合计", "label": "商机预测合计" },
            { "identifierCode": "目标差距", "label": "目标差距" },
            { "identifierCode": "覆盖率 (已签／未签／总)", "label": "覆盖率 (已签／未签／总)" },
            { "identifierCode": "已下单", "label": "已下单" },
            { "identifierCode": "订单缺口", "label": "订单缺口" },
            { "identifierCode": "销售代表", "label": "销售代表" },
            { "identifierCode": "风险提示", "label": "风险提示" }
          ]
        },
        "children": { // 子项表（「查看商机」弹窗）列定义；整页一份
          "slots": {
            "tableFields": [ // 弹窗表列槽位
              { "identifierCode": "商机 ID", "label": "商机 ID" },
              { "identifierCode": "客户", "label": "客户" },
              { "identifierCode": "项目名称", "label": "项目名称" },
              { "identifierCode": "所属销售中心", "label": "所属销售中心" },
              { "identifierCode": "产品类型", "label": "产品类型" },
              { "identifierCode": "电芯型号", "label": "电芯型号" },
              { "identifierCode": "电量", "label": "电量" },
              { "identifierCode": "预测金额", "label": "预测金额" },
              { "identifierCode": "所处阶段", "label": "所处阶段" },
              { "identifierCode": "销售代表", "label": "销售代表" }
            ]
          }
        },
        "rows": [ // 共 10 行；下面只展开 K1
          {
            "客户": "K1",
            "客户分级": "重点客户",
            "规划目标": "0.5GWh",
            "已签单商机预测 (GWh／亿元)": "0.15／0.53",
            "未签单商机预测 (GWh／亿元)": "0.2／0.70",
            "商机预测合计": "0.35GWh",
            "目标差距": "-0.15GWh",
            "覆盖率 (已签／未签／总)": "30.0%／40.0%／70.0%",
            "已下单": "0.13GWh",
            "订单缺口": "0.02GWh",
            "销售代表": "李强",
            "风险提示": "商机未进入投标",
            "商机列表": [ // 当前行子项；与 children.slots 拼弹窗表
              {
                "商机 ID": "SJ-K1-01",
                "客户": "K1",
                "项目名称": "整站储能PACK项目",
                "所属销售中心": "集成商二部",
                "产品类型": "PACK",
                "电芯型号": "MB31",
                "电量": "0.09GWh",
                "预测金额": "3,200万元",
                "所处阶段": "P0 商机获取",
                "销售代表": "李强"
              },
              {
                "商机 ID": "SJ-K1-02",
                "客户": "K1",
                "项目名称": "电力储能电芯项目",
                "所属销售中心": "集成商三部",
                "产品类型": "电芯",
                "电芯型号": "LF280K",
                "电量": "0.07GWh",
                "预测金额": "2,300万元",
                "所处阶段": "P1 技术交流",
                "销售代表": "李强"
              },
              {
                "商机 ID": "SJ-K1-03",
                "客户": "K1",
                "项目名称": "工商业储能配套项目",
                "所属销售中心": "集成商四部",
                "产品类型": "PACK",
                "电芯型号": "MB56",
                "电量": "0.04GWh",
                "预测金额": "1,500万元",
                "所处阶段": "P2 方案推动",
                "销售代表": "李强"
              }
            ]
          }
          // … K2–K10
        ]
      }
    }
  }
}
```

入参-产品部视角：

```plaintext
{
  "cardId": "key-customers-summary",
  "componentType": "ai-summary-card",
  // "componentId": "ai-summary-card-w2rksrk1",
  // "embedPath": [
  //   {
  //     "containerId": "tab-container-zm9eyxne",
  //     "kind": "tab",
  //     "tabId": "tab-1suxx5hd",
  //     "templateId": "2127642876896837635" // 穿透式问题分析-产品部视角
  //   },
  //   {
  //     "containerId": "ai-risk-analysis-cards-kvlojaq0", // 产品部风险卡宿主
  //     "kind": "template",
  //     "templateId": "2127294298512916481"
  //   },
  //   {
  //     "containerId": "tab-container-xd4h0sn6",
  //     "kind": "tab",
  //     "tabId": "tab-hmqc4go9", // 「重点客户」
  //     "templateId": "2127655474614730754"
  //   }
  // ],
  "filters": [
    {
      "identifierCode": "YWLN_D044",
      "operator": { "code": "BETWEEN", "type": "DATE" },
      "value": ["2026-01-01", "2026-12-31"],
      "valueType": "ABSOLUTE"
    }
  ],
  "viewpoint": {
    "label": "产品部视角",
    "value": "产品部视角"
  }
}
```

### 2.6无商机

位置：穿透式分析-商机节点-商机覆盖风险-无商机

示图：

![image.png](https://alidocs.oss-cn-zhangjiakou.aliyuncs.com/res/eonavxLD0jYNjqXx/img/ab3f3492-7a9b-487f-bba1-00f172ce5fc0.png)

入参-总裁视角：

```plaintext
{
  "cardId": "no-opportunity-summary",
  "componentType": "ai-summary-card", // 组件类型，决定出参 schema
  // "componentId": "ai-summary-card-w2rksrk1", // 无商机页 AI 总结卡片实例 id
  // "embedPath": [ // 相对储小策主画布；线上 inject 实测三段
  //   {
  //     "containerId": "tab-container-zm9eyxne", // 储小策顶层 Tab
  //     "kind": "tab",
  //     "tabId": "tab-1suxx5hd", // 「穿透式问题分析」
  //     "templateId": "2127598330674642949" // 穿透式问题分析-总裁视角
  //   },
  //   {
  //     "containerId": "ai-risk-analysis-cards-1a6ugwos", // 风险分析卡片自身作为明细宿主
  //     "kind": "template",
  //     "templateId": "2127294298512916481" // 商机覆盖风险页
  //   },
  //   {
  //     "containerId": "tab-container-xd4h0sn6", // 覆盖风险页内客户分级 Tab
  //     "kind": "tab",
  //     "tabId": "tab-ugsuv54d", // 「无商机」
  //     "templateId": "2127655626582753282" // 无商机明细页
  //   }
  // ],
  "filters": [
    {
      "identifierCode": "YWLN_D044", // 年度维度编码
      "operator": {
        "code": "BETWEEN", // 区间
        "type": "DATE" // 日期
      },
      "value": ["2026-01-01", "2026-12-31"], // 2026 全年
      "valueType": "ABSOLUTE" // 绝对日期
    }
  ],
  "viewpoint": {
    "label": "总裁视角", // 当前页头展示的视角
    "value": "总裁视角"
  }
}
```

出参：

```plaintext
{
  "success": true, // 调用是否成功
  "code": 200, // 业务码，200 表示成功
  "message": "ok", // 提示文案
  "data": {
    "title": "AI 总结", // 卡片标题
    "content": "当前筛选共 **7** 家客户，目标 **4.30 GWh**，商机预测 **0.00 GWh**，覆盖率 **0.0%**。预测缺口 **4.30 GWh**。\n**7** 家尚无商机。缺口优先关注 S8 (0.80 GWh)、S20 (0.70 GWh)、S15 (0.60 GWh)。", // Markdown 总结正文
    "datasets": { // 按目标组件 type 分发；本页填 table-i9qdqx0w
      "table": {
        "slots": {
          "tableFields": [ // 主表列槽位；本页无「查看商机」，不需要 children
            { "identifierCode": "客户", "label": "客户" }, // identifierCode作为rows项的key，label是表头显示名称
            { "identifierCode": "客户分级", "label": "客户分级" },
            { "identifierCode": "规划目标", "label": "规划目标" },
            { "identifierCode": "已签单商机预测 (GWh／亿元)", "label": "已签单商机预测 (GWh／亿元)" },
            { "identifierCode": "未签单商机预测 (GWh／亿元)", "label": "未签单商机预测 (GWh／亿元)" },
            { "identifierCode": "商机预测合计", "label": "商机预测合计" },
            { "identifierCode": "目标差距", "label": "目标差距" },
            { "identifierCode": "覆盖率 (已签／未签／总)", "label": "覆盖率 (已签／未签／总)" },
            { "identifierCode": "已下单", "label": "已下单" },
            { "identifierCode": "订单缺口", "label": "订单缺口" },
            { "identifierCode": "销售代表", "label": "销售代表" },
            { "identifierCode": "风险提示", "label": "风险提示" }
          ]
        },
        "rows": [ // 共 7 行；下面只展开 S8；无商机行不带「商机列表」、也不带 children
          {
            "客户": "S8",
            "客户分级": "战略客户",
            "规划目标": "0.8GWh",
            "已签单商机预测 (GWh／亿元)": "0／0",
            "未签单商机预测 (GWh／亿元)": "0／0",
            "商机预测合计": "0GWh",
            "目标差距": "-0.8GWh",
            "覆盖率 (已签／未签／总)": "0.0%／0.0%／0.0%",
            "已下单": "0GWh",
            "订单缺口": "0GWh",
            "销售代表": "郑凯",
            "风险提示": "无商机"
          }
          // … S15–S20
        ]
      }
    }
  }
}
```

入参-产品部视角：

```plaintext
{
  "cardId": "no-opportunity-summary",
  "componentType": "ai-summary-card", // 组件类型，决定出参 schema
  // "componentId": "ai-summary-card-w2rksrk1", // 无商机页 AI 总结卡片实例 id
  // "embedPath": [ // 相对储小策(产品部)主画布；线上 inject 实测
  //   {
  //     "containerId": "tab-container-zm9eyxne", // 顶层 Tab
  //     "kind": "tab",
  //     "tabId": "tab-1suxx5hd", // 「穿透式问题分析」
  //     "templateId": "2127642876896837635" // 穿透式问题分析-产品部视角
  //   },
  //   {
  //     "containerId": "ai-risk-analysis-cards-kvlojaq0", // 风险分析卡片作为明细宿主
  //     "kind": "template",
  //     "templateId": "2127294298512916481" // 商机覆盖风险页
  //   },
  //   {
  //     "containerId": "tab-container-xd4h0sn6", // 覆盖风险页内客户分级 Tab
  //     "kind": "tab",
  //     "tabId": "tab-ugsuv54d", // 「无商机」
  //     "templateId": "2127655626582753282" // 无商机明细页
  //   }
  // ],
  "filters": [
    {
      "identifierCode": "YWLN_D044", // 年度维度编码
      "operator": {
        "code": "BETWEEN", // 区间
        "type": "DATE" // 日期
      },
      "value": ["2026-01-01", "2026-12-31"], // 2026 全年
      "valueType": "ABSOLUTE" // 绝对日期
    }
  ],
  "viewpoint": {
    "label": "产品部视角", // 页头视角
    "value": "产品部视角"
  }
}
```

### 2.7产品平均售价月度趋势分析

位置：穿透式分析-订单节点-商机恶化风险

示图：![image.png](https://alidocs.oss-cn-zhangjiakou.aliyuncs.com/res/eonavxLD0jYNjqXx/img/cdaacbb8-cfc3-405d-b1fb-eff5ba56aac9.png)

入参-总裁视角：

```plaintext
{
  "cardId": "average-price-trend",
  "componentType": "ai-summary-card", // 组件类型，决定出参 schema
  // "componentId": "ai-summary-card-j5ccclkh", // 产品平均售价 AI 卡实例 id
  // "embedPath": [ // 相对储小策主画布
  //   {
  //     "containerId": "tab-container-zm9eyxne", // 顶层 Tab 容器
  //     "kind": "tab",
  //     "tabId": "tab-1suxx5hd", // 「穿透式问题分析」
  //     "templateId": "2127598330674642949" // 穿透式问题分析-总裁视角
  //   },
  //   {
  //     "containerId": "ai-risk-analysis-cards-1a6ugwos", // 风险卡宿主
  //     "kind": "template",
  //     "templateId": "2127294570450616322" // 价格恶化风险明细页
  //   }
  // ],
  "filters": [
    {
      "identifierCode": "YWLN_D044", // 年度维度编码
      "operator": { "code": "BETWEEN", "type": "DATE" }, // 区间 · 日期
      "value": ["2026-01-01", "2026-12-31"], // 2026 全年
      "valueType": "ABSOLUTE" // 绝对日期
    }
  ],
  "viewpoint": {
    "label": "总裁视角", // 页头视角
    "value": "总裁视角"
  }
}
```

出参：

```plaintext
{
  "success": true, // 调用是否成功
  "code": 200, // 业务码，200 表示成功
  "message": "ok", // 提示文案
  "data": {
    "title": "AI 分析", // 卡片标题
    "content": "按 10 月相对 1 月的降幅比较，以下三个型号降幅最大（示例数据）。\n**LF280K 降 22.0%**，平均售价由 0.422 降至 0.329 元／Wh，减少 0.093 元／Wh。\n**MB31 降 18.7%**，平均售价由 0.461 降至 0.375 元／Wh，减少 0.086 元／Wh。\n**MB56 降 16.5%**，平均售价由 0.515 降至 0.430 元／Wh，减少 0.085 元／Wh。", // Markdown 总结正文
    "datasets": {
      "line": { // 按目标组件 type=line 分发；AI 卡 aiFeedTargets 指向下方折线
        "slots": {
          "categoryAxis": [{ "identifierCode": "month", "label": "月份", "fieldType": "Dimension" }], // 类目轴
          "valueAxis": [{ "identifierCode": "price", "label": "产品平均售价", "fieldType": "Indicator" }] // 数值轴
        },
        "rows": [ // 1–10 月加权均价；指标单元格带单位
          { "month": "1月", "price": { "value": 0.45, "unit": "元／Wh", "formatValue": "0.450" } },
          { "month": "2月", "price": { "value": 0.427, "unit": "元／Wh", "formatValue": "0.427" } },
          { "month": "3月", "price": { "value": 0.448, "unit": "元／Wh", "formatValue": "0.448" } },
          { "month": "4月", "price": { "value": 0.406, "unit": "元／Wh", "formatValue": "0.406" } },
          { "month": "5月", "price": { "value": 0.431, "unit": "元／Wh", "formatValue": "0.431" } },
          { "month": "6月", "price": { "value": 0.395, "unit": "元／Wh", "formatValue": "0.395" } },
          { "month": "7月", "price": { "value": 0.413, "unit": "元／Wh", "formatValue": "0.413" } },
          { "month": "8月", "price": { "value": 0.379, "unit": "元／Wh", "formatValue": "0.379" } },
          { "month": "9月", "price": { "value": 0.394, "unit": "元／Wh", "formatValue": "0.394" } },
          { "month": "10月", "price": { "value": 0.377, "unit": "元／Wh", "formatValue": "0.377" } }
        ]
      }
    }
  }
}
```

入参-产品部视角：

```plaintext
{
  "cardId": "average-price-trend",
  "componentType": "ai-summary-card", // 组件类型，决定出参 schema
  // "componentId": "ai-summary-card-j5ccclkh", // 产品平均售价 AI 卡实例 id
  // "embedPath": [ // 相对储小策(产品部)主画布
  //   {
  //     "containerId": "tab-container-zm9eyxne", // 顶层 Tab 容器
  //     "kind": "tab",
  //     "tabId": "tab-1suxx5hd", // 「穿透式问题分析」
  //     "templateId": "2127642876896837635" // 穿透式问题分析-产品部视角
  //   },
  //   {
  //     "containerId": "ai-risk-analysis-cards-kvlojaq0", // 产品部风险卡宿主
  //     "kind": "template",
  //     "templateId": "2127294570450616322" // 价格恶化风险明细页
  //   }
  // ],
  "filters": [
    {
      "identifierCode": "YWLN_D044", // 年度维度编码
      "operator": { "code": "BETWEEN", "type": "DATE" }, // 区间 · 日期
      "value": ["2026-01-01", "2026-12-31"], // 2026 全年
      "valueType": "ABSOLUTE" // 绝对日期
    }
  ],
  "viewpoint": {
    "label": "产品部视角", // 页头视角
    "value": "产品部视角"
  }
}
```

### 2.8红区订单产品平均售价月度趋势分析

位置：穿透式分析-订单节点-商机恶化风险

示图：

![image.png](https://alidocs.oss-cn-zhangjiakou.aliyuncs.com/res/eonavxLD0jYNjqXx/img/8027183b-4e0a-48af-ab9f-4d1882f7f720.png)

入参-总裁视角：

```plaintext
{
  "cardId": "red-zone-average-price-trend",
  "componentType": "ai-summary-card", // 组件类型，决定出参 schema
  // "componentId": "ai-summary-card-2aeqklgz", // 红区均价 AI 卡实例 id
  // "embedPath": [ // 相对储小策主画布
  //   {
  //     "containerId": "tab-container-zm9eyxne", // 顶层 Tab 容器
  //     "kind": "tab",
  //     "tabId": "tab-1suxx5hd", // 「穿透式问题分析」
  //     "templateId": "2127598330674642949" // 穿透式问题分析-总裁视角
  //   },
  //   {
  //     "containerId": "ai-risk-analysis-cards-1a6ugwos", // 风险卡宿主
  //     "kind": "template",
  //     "templateId": "2127294570450616322" // 价格恶化风险明细页
  //   }
  // ],
  "filters": [
    {
      "identifierCode": "YWLN_D044", // 年度维度编码
      "operator": { "code": "BETWEEN", "type": "DATE" }, // 区间 · 日期
      "value": ["2026-01-01", "2026-12-31"], // 2026 全年
      "valueType": "ABSOLUTE" // 绝对日期
    }
  ],
  "viewpoint": {
    "label": "总裁视角", // 页头视角
    "value": "总裁视角"
  }
}
```

出参：

```plaintext
{
  "success": true, // 调用是否成功
  "code": 200, // 业务码，200 表示成功
  "message": "ok", // 提示文案
  "data": {
    "title": "AI 分析", // 卡片标题
    "content": "**按产品型号** MB56 平均售价从 1 月到 10 月逐月下降，由 0.515 降至 0.430 元／Wh，降幅 16.5%。LF280K 从 6 月到 10 月逐月下降 14.1%，红区订单电量占比从 1 月的 10.5% 升至 10 月的 23.8%。\n**按客户** S1 战略客户 的订单均价从 1 月到 10 月逐月下降，由 0.451 降至 0.341 元／Wh，降幅 24.4%。K1 核心客户 的订单均价从 1 月到 10 月逐月下降，由 0.438 降至 0.350 元／Wh，降幅 20.1%。", // Markdown 总结正文
    "datasets": {
      "line": { // 按目标组件 type=line 分发；填「红区订单产品平均售价」折线
        "slots": {
          "categoryAxis": [{ "identifierCode": "month", "label": "月份", "fieldType": "Dimension" }], // 类目轴
          "valueAxis": [{ "identifierCode": "price", "label": "红区订单产品平均售价", "fieldType": "Indicator" }] // 数值轴
        },
        "rows": [ // 1–10 月红区均价；指标单元格带单位
          { "month": "1月", "price": { "value": 0.422, "unit": "元／Wh", "formatValue": "0.422" } },
          { "month": "2月", "price": { "value": 0.415, "unit": "元／Wh", "formatValue": "0.415" } },
          { "month": "3月", "price": { "value": 0.408, "unit": "元／Wh", "formatValue": "0.408" } },
          { "month": "4月", "price": { "value": 0.398, "unit": "元／Wh", "formatValue": "0.398" } },
          { "month": "5月", "price": { "value": 0.389, "unit": "元／Wh", "formatValue": "0.389" } },
          { "month": "6月", "price": { "value": 0.384, "unit": "元／Wh", "formatValue": "0.384" } },
          { "month": "7月", "price": { "value": 0.378, "unit": "元／Wh", "formatValue": "0.378" } },
          { "month": "8月", "price": { "value": 0.367, "unit": "元／Wh", "formatValue": "0.367" } },
          { "month": "9月", "price": { "value": 0.358, "unit": "元／Wh", "formatValue": "0.358" } },
          { "month": "10月", "price": { "value": 0.349, "unit": "元／Wh", "formatValue": "0.349" } }
        ]
      }
    }
  }
}
```

入参-产品部视角：

```plaintext
{
  "cardId": "red-zone-average-price-trend",
  "componentType": "ai-summary-card", // 组件类型，决定出参 schema
  // "componentId": "ai-summary-card-2aeqklgz", // 红区均价 AI 卡实例 id
  // "embedPath": [ // 相对储小策(产品部)主画布
  //   {
  //     "containerId": "tab-container-zm9eyxne", // 顶层 Tab 容器
  //     "kind": "tab",
  //     "tabId": "tab-1suxx5hd", // 「穿透式问题分析」
  //     "templateId": "2127642876896837635" // 穿透式问题分析-产品部视角
  //   },
  //   {
  //     "containerId": "ai-risk-analysis-cards-kvlojaq0", // 产品部风险卡宿主
  //     "kind": "template",
  //     "templateId": "2127294570450616322" // 价格恶化风险明细页
  //   }
  // ],
  "filters": [
    {
      "identifierCode": "YWLN_D044", // 年度维度编码
      "operator": { "code": "BETWEEN", "type": "DATE" }, // 区间 · 日期
      "value": ["2026-01-01", "2026-12-31"], // 2026 全年
      "valueType": "ABSOLUTE" // 绝对日期
    }
  ],
  "viewpoint": {
    "label": "产品部视角", // 页头视角
    "value": "产品部视角"
  }
}
```

### 2.9大客户销售额增长与价格分析趋势图

位置：穿透式分析-订单节点-商机恶化风险

示图：

![image.png](https://alidocs.oss-cn-zhangjiakou.aliyuncs.com/res/eonavxLD0jYNjqXx/img/66071a28-ec0d-44f3-84d4-484bf04eb9b7.png)

入参-总裁视角：

```plaintext
{
  "cardId": "key-customer-sales-price-trend",
  "componentType": "ai-summary-card", // 组件类型，决定出参 schema
  // "componentId": "ai-summary-card-o6bbycvy", // 大客户双轴 AI 卡实例 id
  // "embedPath": [ // 相对储小策主画布
  //   {
  //     "containerId": "tab-container-zm9eyxne", // 顶层 Tab 容器
  //     "kind": "tab",
  //     "tabId": "tab-1suxx5hd", // 「穿透式问题分析」
  //     "templateId": "2127598330674642949" // 穿透式问题分析-总裁视角
  //   },
  //   {
  //     "containerId": "ai-risk-analysis-cards-1a6ugwos", // 风险卡宿主
  //     "kind": "template",
  //     "templateId": "2127294570450616322" // 价格恶化风险明细页
  //   }
  // ],
  "filters": [
    {
      "identifierCode": "YWLN_D044", // 年度维度编码
      "operator": { "code": "BETWEEN", "type": "DATE" }, // 区间 · 日期
      "value": ["2026-01-01", "2026-12-31"], // 2026 全年
      "valueType": "ABSOLUTE" // 绝对日期
    }
  ],
  "viewpoint": {
    "label": "总裁视角", // 页头视角
    "value": "总裁视角"
  }
}
```

出参：

```plaintext
{
  "success": true, // 调用是否成功
  "code": 200, // 业务码，200 表示成功
  "message": "ok", // 提示文案
  "data": {
    "title": "AI 分析", // 卡片标题
    "content": "战略与核心客户样本的月销售额由 3.67 增至 4.73 亿元，较 1 月增长 **28.9%**。同期加权平均售价由 0.453 降至 0.370 元／Wh，降幅 **18.2%**。\n**S1 战略客户 降幅最大**，均价由 0.451 降至 0.341 元／Wh，下降 24.4%。同期月销售额由 1.18 增至 1.56 亿元。K1 核心客户 价格降幅为 20.1%，在样本中排第二。", // Markdown 总结正文
    "datasets": {
      "dual-line": { // 按目标组件 type=dual-line 分发；左轴增长、右轴售价
        "slots": {
          "categoryAxis": [{ "identifierCode": "month", "label": "月份", "fieldType": "Dimension" }], // 类目轴
          "leftAxis": [{ "identifierCode": "growth", "label": "销售额较 1 月增长", "fieldType": "Indicator", "seriesType": "line" }], // 左轴：增长
          "rightAxis": [{ "identifierCode": "price", "label": "平均售价", "fieldType": "Indicator", "seriesType": "line" }] // 右轴：售价
        },
        "rows": [ // growth 单位 %；price 单位 元／Wh
          { "month": "1月", "growth": { "value": 0, "unit": "%", "formatValue": "0" }, "price": { "value": 0.453, "unit": "元／Wh", "formatValue": "0.453" } },
          { "month": "2月", "growth": { "value": 4.9, "unit": "%", "formatValue": "4.9" }, "price": { "value": 0.442, "unit": "元／Wh", "formatValue": "0.442" } },
          { "month": "3月", "growth": { "value": 2.7, "unit": "%", "formatValue": "2.7" }, "price": { "value": 0.447, "unit": "元／Wh", "formatValue": "0.447" } },
          { "month": "4月", "growth": { "value": 11.4, "unit": "%", "formatValue": "11.4" }, "price": { "value": 0.423, "unit": "元／Wh", "formatValue": "0.423" } },
          { "month": "5月", "growth": { "value": 9.5, "unit": "%", "formatValue": "9.5" }, "price": { "value": 0.424, "unit": "元／Wh", "formatValue": "0.424" } },
          { "month": "6月", "growth": { "value": 17.4, "unit": "%", "formatValue": "17.4" }, "price": { "value": 0.405, "unit": "元／Wh", "formatValue": "0.405" } },
          { "month": "7月", "growth": { "value": 14.4, "unit": "%", "formatValue": "14.4" }, "price": { "value": 0.404, "unit": "元／Wh", "formatValue": "0.404" } },
          { "month": "8月", "growth": { "value": 24, "unit": "%", "formatValue": "24" }, "price": { "value": 0.386, "unit": "元／Wh", "formatValue": "0.386" } },
          { "month": "9月", "growth": { "value": 22.9, "unit": "%", "formatValue": "22.9" }, "price": { "value": 0.383, "unit": "元／Wh", "formatValue": "0.383" } },
          { "month": "10月", "growth": { "value": 28.9, "unit": "%", "formatValue": "28.9" }, "price": { "value": 0.37, "unit": "元／Wh", "formatValue": "0.370" } }
        ]
      }
    }
  }
}
```

入参-产品部视角：

```plaintext
{
  "cardId": "key-customer-sales-price-trend",
  "componentType": "ai-summary-card", // 组件类型，决定出参 schema
  // "componentId": "ai-summary-card-o6bbycvy", // 大客户双轴 AI 卡实例 id
  // "embedPath": [ // 相对储小策(产品部)主画布
  //   {
  //     "containerId": "tab-container-zm9eyxne", // 顶层 Tab 容器
  //     "kind": "tab",
  //     "tabId": "tab-1suxx5hd", // 「穿透式问题分析」
  //     "templateId": "2127642876896837635" // 穿透式问题分析-产品部视角
  //   },
  //   {
  //     "containerId": "ai-risk-analysis-cards-kvlojaq0", // 产品部风险卡宿主
  //     "kind": "template",
  //     "templateId": "2127294570450616322" // 价格恶化风险明细页
  //   }
  // ],
  "filters": [
    {
      "identifierCode": "YWLN_D044", // 年度维度编码
      "operator": { "code": "BETWEEN", "type": "DATE" }, // 区间 · 日期
      "value": ["2026-01-01", "2026-12-31"], // 2026 全年
      "valueType": "ABSOLUTE" // 绝对日期
    }
  ],
  "viewpoint": {
    "label": "产品部视角", // 页头视角
    "value": "产品部视角"
  }
}
```

### 2.10产品结构变化

位置：穿透式分析-订单节点-结构变化风险

示图：

![image.png](https://alidocs.oss-cn-zhangjiakou.aliyuncs.com/res/eonavxLD0jYNjqXx/img/32691844-dbed-4211-bfcf-74055e94d7b1.png)

入参-总裁视角：

```plaintext
{
  "cardId": "product-mix-summary",
  "componentType": "ai-summary-card", // 组件类型，决定出参 schema
  // "componentId": "ai-summary-card-a3qzhyj6", // 产品结构 AI 卡实例 id
  // "embedPath": [ // 相对储小策主画布
  //   {
  //     "containerId": "tab-container-zm9eyxne", // 顶层 Tab
  //     "kind": "tab",
  //     "tabId": "tab-1suxx5hd", // 「穿透式问题分析」
  //     "templateId": "2127598330674642949" // 穿透式问题分析-总裁视角
  //   },
  //   {
  //     "containerId": "ai-risk-analysis-cards-1a6ugwos", // 风险卡宿主
  //     "kind": "template",
  //     "templateId": "2127294461654564866" // 结构变化风险-总裁明细页
  //   }
  // ],
  "filters": [
    {
      "identifierCode": "YWLN_D044", // 年度维度
      "operator": { "code": "BETWEEN", "type": "DATE" }, // 区间 · 日期
      "value": ["2026-01-01", "2026-12-31"], // 2026 全年
      "valueType": "ABSOLUTE" // 绝对日期
    }
  ],
  "viewpoint": {
    "label": "总裁视角", // 页头视角
    "value": "总裁视角"
  }
}
```

出参：

```plaintext
{
  "success": true, // 调用是否成功
  "code": 200, // 业务码，200 表示成功
  "message": "ok", // 提示文案
  "data": {
    "title": "AI 分析", // 卡片标题
    "content": "10 月电芯占 **86%**，仍是主要出货类型。PACK 占比从 1 月的 7.1% 升至 10 月的 12%，在 7 月达到最高的 **25.3%**。", // Markdown 总结
    "datasets": {
      "stacked-bar": { // 按 mockPreset=stacked-bar 分发；喂 bar-cnozf23t；指标 stack=stack
        "slots": {
          "categoryAxis": [{ "identifierCode": "月份", "label": "月份", "fieldType": "Dimension" }], // 类目轴
          "valueAxis": [ // 堆积系列
            { "identifierCode": "电芯", "label": "电芯", "fieldType": "Indicator", "stack": "stack" },
            { "identifierCode": "PACK", "label": "PACK", "fieldType": "Indicator", "stack": "stack" },
            { "identifierCode": "其他", "label": "其他", "fieldType": "Indicator", "stack": "stack" }
          ]
        },
        "rows": [ // 1–10 月占比，合计 100%；单位 %
          { "月份": "1月", "电芯": { "value": 91.6, "unit": "%", "formatValue": "91.6" }, "PACK": { "value": 7.1, "unit": "%", "formatValue": "7.1" }, "其他": { "value": 1.3, "unit": "%", "formatValue": "1.3" } },
          { "月份": "2月", "电芯": { "value": 91.9, "unit": "%", "formatValue": "91.9" }, "PACK": { "value": 7.1, "unit": "%", "formatValue": "7.1" }, "其他": { "value": 1, "unit": "%", "formatValue": "1" } },
          { "月份": "3月", "电芯": { "value": 85.3, "unit": "%", "formatValue": "85.3" }, "PACK": { "value": 13.7, "unit": "%", "formatValue": "13.7" }, "其他": { "value": 1, "unit": "%", "formatValue": "1" } },
          { "月份": "4月", "电芯": { "value": 76.5, "unit": "%", "formatValue": "76.5" }, "PACK": { "value": 21, "unit": "%", "formatValue": "21" }, "其他": { "value": 2.5, "unit": "%", "formatValue": "2.5" } },
          { "月份": "5月", "电芯": { "value": 82.1, "unit": "%", "formatValue": "82.1" }, "PACK": { "value": 16.9, "unit": "%", "formatValue": "16.9" }, "其他": { "value": 1, "unit": "%", "formatValue": "1" } },
          { "月份": "6月", "电芯": { "value": 77.9, "unit": "%", "formatValue": "77.9" }, "PACK": { "value": 19.9, "unit": "%", "formatValue": "19.9" }, "其他": { "value": 2.2, "unit": "%", "formatValue": "2.2" } },
          { "月份": "7月", "电芯": { "value": 73.2, "unit": "%", "formatValue": "73.2" }, "PACK": { "value": 25.3, "unit": "%", "formatValue": "25.3" }, "其他": { "value": 1.5, "unit": "%", "formatValue": "1.5" } },
          { "月份": "8月", "电芯": { "value": 77.8, "unit": "%", "formatValue": "77.8" }, "PACK": { "value": 20.9, "unit": "%", "formatValue": "20.9" }, "其他": { "value": 1.3, "unit": "%", "formatValue": "1.3" } },
          { "月份": "9月", "电芯": { "value": 77.7, "unit": "%", "formatValue": "77.7" }, "PACK": { "value": 21.2, "unit": "%", "formatValue": "21.2" }, "其他": { "value": 1.1, "unit": "%", "formatValue": "1.1" } },
          { "月份": "10月", "电芯": { "value": 86, "unit": "%", "formatValue": "86" }, "PACK": { "value": 12, "unit": "%", "formatValue": "12" }, "其他": { "value": 2, "unit": "%", "formatValue": "2" } }
        ]
      }
    }
  }
}
```

入参-产品部视角：

```plaintext
{
  "cardId": "product-mix-summary",
  "componentType": "ai-summary-card", // 组件类型，决定出参 schema
  // "componentId": "ai-summary-card-a3qzhyj6", // 产品结构 AI 卡实例 id（两视角同 id）
  // "embedPath": [ // 相对储小策(产品部)主画布
  //   {
  //     "containerId": "tab-container-zm9eyxne", // 顶层 Tab
  //     "kind": "tab",
  //     "tabId": "tab-1suxx5hd", // 「穿透式问题分析」
  //     "templateId": "2127642876896837635" // 穿透式问题分析-产品部视角
  //   },
  //   {
  //     "containerId": "ai-risk-analysis-cards-kvlojaq0", // 产品部风险卡宿主
  //     "kind": "template",
  //     "templateId": "2130129048030732290" // 结构变化风险-产品部明细页
  //   }
  // ],
  "filters": [
    {
      "identifierCode": "YWLN_D044", // 年度维度
      "operator": { "code": "BETWEEN", "type": "DATE" },
      "value": ["2026-01-01", "2026-12-31"],
      "valueType": "ABSOLUTE"
    }
  ],
  "viewpoint": {
    "label": "产品部视角",
    "value": "产品部视角"
  }
}
```

### 2.11客户结构变化

位置：穿透式分析-订单节点-结构变化风险

示图：

![image.png](https://alidocs.oss-cn-zhangjiakou.aliyuncs.com/res/eonavxLD0jYNjqXx/img/09328e7e-5953-4ea2-9206-60bd2a364ec9.png)

入参-总裁视角：

```plaintext
{
  "cardId": "customer-mix-summary",
  "componentType": "ai-summary-card", // 组件类型，决定出参 schema
  // "componentId": "ai-summary-card-w8f7z5wn", // 客户结构 AI 卡实例 id
  // "embedPath": [
  //   {
  //     "containerId": "tab-container-zm9eyxne",
  //     "kind": "tab",
  //     "tabId": "tab-1suxx5hd",
  //     "templateId": "2127598330674642949" // 穿透式问题分析-总裁视角
  //   },
  //   {
  //     "containerId": "ai-risk-analysis-cards-1a6ugwos",
  //     "kind": "template",
  //     "templateId": "2127294461654564866" // 结构变化风险-总裁明细页
  //   }
  // ],
  "filters": [
    {
      "identifierCode": "YWLN_D044",
      "operator": { "code": "BETWEEN", "type": "DATE" },
      "value": ["2026-01-01", "2026-12-31"],
      "valueType": "ABSOLUTE"
    }
  ],
  "viewpoint": {
    "label": "总裁视角",
    "value": "总裁视角"
  }
}
```

出参：

```plaintext
{
  "success": true,
  "code": 200,
  "message": "ok",
  "data": {
    "title": "AI 分析",
    "content": "10 月战略、重要和一般客户的发货占比分别为 **43%、37%、20%**。战略客户占比在 4 月最低（42%），在 6 月最高（**46%**）。",
    "datasets": {
      "stacked-bar": { // 喂 bar-fir7af89
        "slots": {
          "categoryAxis": [{ "identifierCode": "月份", "label": "月份", "fieldType": "Dimension" }],
          "valueAxis": [
            { "identifierCode": "战略", "label": "战略", "fieldType": "Indicator", "stack": "stack" },
            { "identifierCode": "重要", "label": "重要", "fieldType": "Indicator", "stack": "stack" },
            { "identifierCode": "一般", "label": "一般", "fieldType": "Indicator", "stack": "stack" }
          ]
        },
        "rows": [
          { "月份": "1月", "战略": { "value": 43, "unit": "%", "formatValue": "43" }, "重要": { "value": 36, "unit": "%", "formatValue": "36" }, "一般": { "value": 21, "unit": "%", "formatValue": "21" } },
          { "月份": "2月", "战略": { "value": 44, "unit": "%", "formatValue": "44" }, "重要": { "value": 35, "unit": "%", "formatValue": "35" }, "一般": { "value": 21, "unit": "%", "formatValue": "21" } },
          { "月份": "3月", "战略": { "value": 45, "unit": "%", "formatValue": "45" }, "重要": { "value": 35, "unit": "%", "formatValue": "35" }, "一般": { "value": 20, "unit": "%", "formatValue": "20" } },
          { "月份": "4月", "战略": { "value": 42, "unit": "%", "formatValue": "42" }, "重要": { "value": 37, "unit": "%", "formatValue": "37" }, "一般": { "value": 21, "unit": "%", "formatValue": "21" } },
          { "月份": "5月", "战略": { "value": 44, "unit": "%", "formatValue": "44" }, "重要": { "value": 36, "unit": "%", "formatValue": "36" }, "一般": { "value": 20, "unit": "%", "formatValue": "20" } },
          { "月份": "6月", "战略": { "value": 46, "unit": "%", "formatValue": "46" }, "重要": { "value": 35, "unit": "%", "formatValue": "35" }, "一般": { "value": 19, "unit": "%", "formatValue": "19" } },
          { "月份": "7月", "战略": { "value": 43, "unit": "%", "formatValue": "43" }, "重要": { "value": 37, "unit": "%", "formatValue": "37" }, "一般": { "value": 20, "unit": "%", "formatValue": "20" } },
          { "月份": "8月", "战略": { "value": 45, "unit": "%", "formatValue": "45" }, "重要": { "value": 35, "unit": "%", "formatValue": "35" }, "一般": { "value": 20, "unit": "%", "formatValue": "20" } },
          { "月份": "9月", "战略": { "value": 44, "unit": "%", "formatValue": "44" }, "重要": { "value": 36, "unit": "%", "formatValue": "36" }, "一般": { "value": 20, "unit": "%", "formatValue": "20" } },
          { "月份": "10月", "战略": { "value": 43, "unit": "%", "formatValue": "43" }, "重要": { "value": 37, "unit": "%", "formatValue": "37" }, "一般": { "value": 20, "unit": "%", "formatValue": "20" } }
        ]
      }
    }
  }
}
```

入参-产品部视角：

```plaintext
{
  "cardId": "customer-mix-summary",
  "componentType": "ai-summary-card",
  // "componentId": "ai-summary-card-w8f7z5wn",
  // "embedPath": [
  //   {
  //     "containerId": "tab-container-zm9eyxne",
  //     "kind": "tab",
  //     "tabId": "tab-1suxx5hd",
  //     "templateId": "2127642876896837635" // 穿透式问题分析-产品部视角
  //   },
  //   {
  //     "containerId": "ai-risk-analysis-cards-kvlojaq0",
  //     "kind": "template",
  //     "templateId": "2130129048030732290" // 结构变化风险-产品部明细页
  //   }
  // ],
  "filters": [
    {
      "identifierCode": "YWLN_D044",
      "operator": { "code": "BETWEEN", "type": "DATE" },
      "value": ["2026-01-01", "2026-12-31"],
      "valueType": "ABSOLUTE"
    }
  ],
  "viewpoint": {
    "label": "产品部视角",
    "value": "产品部视角"
  }
}
```

### 2.12区域结构变化（总裁）/ 销售部结构变化（产品部）

位置：穿透式分析-订单节点-结构变化风险

示图：

总裁视角：

![image.png](https://alidocs.oss-cn-zhangjiakou.aliyuncs.com/res/eonavxLD0jYNjqXx/img/8bf207c8-7487-407e-b439-0146a33ee2d3.png)

产品部视角：

![image.png](https://alidocs.oss-cn-zhangjiakou.aliyuncs.com/res/eonavxLD0jYNjqXx/img/01013849-4e81-4d5c-8c4b-5dd6729f6502.png)

入参-总裁视角：

```plaintext
{
  "cardId": "regional-sales-mix-summary",
  "componentType": "ai-summary-card", // 组件类型，决定出参 schema
  // "componentId": "ai-summary-card-b06j3v23", // 第三张 AI 卡实例 id
  // "embedPath": [
  //   {
  //     "containerId": "tab-container-zm9eyxne",
  //     "kind": "tab",
  //     "tabId": "tab-1suxx5hd",
  //     "templateId": "2127598330674642949" // 穿透式问题分析-总裁视角
  //   },
  //   {
  //     "containerId": "ai-risk-analysis-cards-1a6ugwos",
  //     "kind": "template",
  //     "templateId": "2127294461654564866" // 结构变化风险-总裁明细页
  //   }
  // ],
  "filters": [
    {
      "identifierCode": "YWLN_D044",
      "operator": { "code": "BETWEEN", "type": "DATE" },
      "value": ["2026-01-01", "2026-12-31"],
      "valueType": "ABSOLUTE"
    }
  ],
  "viewpoint": {
    "label": "总裁视角",
    "value": "总裁视角"
  }
}
```

出参-总裁视角：

```plaintext
{
  "success": true,
  "code": 200,
  "message": "ok",
  "data": {
    "title": "AI 分析",
    "content": "国内发货占比从 1 月的 65% 降至 10 月的 **61%**，在 8 月最低（**60%**）。同期国外占比由 35% 升至 39%。", // 区域口径
    "datasets": {
      "stacked-bar": { // 喂 bar-37mdyj4k；系列为国内/国外
        "slots": {
          "categoryAxis": [{ "identifierCode": "月份", "label": "月份", "fieldType": "Dimension" }],
          "valueAxis": [
            { "identifierCode": "国内", "label": "国内", "fieldType": "Indicator", "stack": "stack" },
            { "identifierCode": "国外", "label": "国外", "fieldType": "Indicator", "stack": "stack" }
          ]
        },
        "rows": [
          { "月份": "1月", "国内": { "value": 65, "unit": "%", "formatValue": "65" }, "国外": { "value": 35, "unit": "%", "formatValue": "35" } },
          { "月份": "2月", "国内": { "value": 64, "unit": "%", "formatValue": "64" }, "国外": { "value": 36, "unit": "%", "formatValue": "36" } },
          { "月份": "3月", "国内": { "value": 66, "unit": "%", "formatValue": "66" }, "国外": { "value": 34, "unit": "%", "formatValue": "34" } },
          { "月份": "4月", "国内": { "value": 63, "unit": "%", "formatValue": "63" }, "国外": { "value": 37, "unit": "%", "formatValue": "37" } },
          { "月份": "5月", "国内": { "value": 62, "unit": "%", "formatValue": "62" }, "国外": { "value": 38, "unit": "%", "formatValue": "38" } },
          { "月份": "6月", "国内": { "value": 63, "unit": "%", "formatValue": "63" }, "国外": { "value": 37, "unit": "%", "formatValue": "37" } },
          { "月份": "7月", "国内": { "value": 61, "unit": "%", "formatValue": "61" }, "国外": { "value": 39, "unit": "%", "formatValue": "39" } },
          { "月份": "8月", "国内": { "value": 60, "unit": "%", "formatValue": "60" }, "国外": { "value": 40, "unit": "%", "formatValue": "40" } },
          { "月份": "9月", "国内": { "value": 62, "unit": "%", "formatValue": "62" }, "国外": { "value": 38, "unit": "%", "formatValue": "38" } },
          { "月份": "10月", "国内": { "value": 61, "unit": "%", "formatValue": "61" }, "国外": { "value": 39, "unit": "%", "formatValue": "39" } }
        ]
      }
    }
  }
}
```

入参-产品部视角：

```plaintext
{
  "cardId": "regional-sales-mix-summary",
  "componentType": "ai-summary-card",
  // "componentId": "ai-summary-card-b06j3v23", // 与总裁同实例 id（克隆页）
  // "embedPath": [
  //   {
  //     "containerId": "tab-container-zm9eyxne",
  //     "kind": "tab",
  //     "tabId": "tab-1suxx5hd",
  //     "templateId": "2127642876896837635" // 穿透式问题分析-产品部视角
  //   },
  //   {
  //     "containerId": "ai-risk-analysis-cards-kvlojaq0",
  //     "kind": "template",
  //     "templateId": "2130129048030732290" // 结构变化风险-产品部明细页
  //   }
  // ],
  "filters": [
    {
      "identifierCode": "YWLN_D044",
      "operator": { "code": "BETWEEN", "type": "DATE" },
      "value": ["2026-01-01", "2026-12-31"],
      "valueType": "ABSOLUTE"
    }
  ],
  "viewpoint": {
    "label": "产品部视角",
    "value": "产品部视角"
  }
}
```

出参-产品部视角（维度不一样）：

```plaintext
{
  "success": true,
  "code": 200,
  "message": "ok",
  "data": {
    "title": "AI 分析",
    "content": "运营商销售部发货占比从 1 月的 65% 降至 10 月的 **61%**，在 8 月最低（**60%**）。同期集成商销售部占比由 35% 升至 39%。", // 销售部口径；数值同区域卡
    "datasets": {
      "stacked-bar": { // 喂 bar-37mdyj4k；系列为运营商/集成商销售部
        "slots": {
          "categoryAxis": [{ "identifierCode": "月份", "label": "月份", "fieldType": "Dimension" }],
          "valueAxis": [
            { "identifierCode": "运营商销售部", "label": "运营商销售部", "fieldType": "Indicator", "stack": "stack" },
            { "identifierCode": "集成商销售部", "label": "集成商销售部", "fieldType": "Indicator", "stack": "stack" }
          ]
        },
        "rows": [
          { "月份": "1月", "运营商销售部": { "value": 65, "unit": "%", "formatValue": "65" }, "集成商销售部": { "value": 35, "unit": "%", "formatValue": "35" } },
          { "月份": "2月", "运营商销售部": { "value": 64, "unit": "%", "formatValue": "64" }, "集成商销售部": { "value": 36, "unit": "%", "formatValue": "36" } },
          { "月份": "3月", "运营商销售部": { "value": 66, "unit": "%", "formatValue": "66" }, "集成商销售部": { "value": 34, "unit": "%", "formatValue": "34" } },
          { "月份": "4月", "运营商销售部": { "value": 63, "unit": "%", "formatValue": "63" }, "集成商销售部": { "value": 37, "unit": "%", "formatValue": "37" } },
          { "月份": "5月", "运营商销售部": { "value": 62, "unit": "%", "formatValue": "62" }, "集成商销售部": { "value": 38, "unit": "%", "formatValue": "38" } },
          { "月份": "6月", "运营商销售部": { "value": 63, "unit": "%", "formatValue": "63" }, "集成商销售部": { "value": 37, "unit": "%", "formatValue": "37" } },
          { "月份": "7月", "运营商销售部": { "value": 61, "unit": "%", "formatValue": "61" }, "集成商销售部": { "value": 39, "unit": "%", "formatValue": "39" } },
          { "月份": "8月", "运营商销售部": { "value": 60, "unit": "%", "formatValue": "60" }, "集成商销售部": { "value": 40, "unit": "%", "formatValue": "40" } },
          { "月份": "9月", "运营商销售部": { "value": 62, "unit": "%", "formatValue": "62" }, "集成商销售部": { "value": 38, "unit": "%", "formatValue": "38" } },
          { "月份": "10月", "运营商销售部": { "value": 61, "unit": "%", "formatValue": "61" }, "集成商销售部": { "value": 39, "unit": "%", "formatValue": "39" } }
        ]
      }
    }
  }
}
```

### 2.13订单取消与变更电量占比月度趋势

位置：穿透式分析-交付节点-产销协同风险

示图：

![image.png](https://alidocs.oss-cn-zhangjiakou.aliyuncs.com/res/eonavxLD0jYNjqXx/img/6abfec8f-777e-468f-a4af-76f8be61644c.png)

入参-总裁视角：

```plaintext
{
  "cardId": "order-cancellation-change-trend",
  "componentType": "ai-summary-card", // 组件类型，决定出参 schema
  // "componentId": "ai-summary-card-0emmir7s", // 订单取消与变更 AI 卡
  // "embedPath": [ // 相对储小策主画布
  //   {
  //     "containerId": "tab-container-zm9eyxne", // 顶层 Tab
  //     "kind": "tab",
  //     "tabId": "tab-1suxx5hd", // 「穿透式问题分析」
  //     "templateId": "2127598330674642949" // 穿透式问题分析-总裁视角
  //   },
  //   {
  //     "containerId": "ai-risk-analysis-cards-1a6ugwos", // 风险卡宿主
  //     "kind": "template",
  //     "templateId": "2127294667360010241" // 产销协同风险明细页（两视角共用）
  //   }
  // ],
  "filters": [
    {
      "identifierCode": "YWLN_D044", // 年度维度
      "operator": { "code": "BETWEEN", "type": "DATE" },
      "value": ["2026-01-01", "2026-12-31"], // 2026 全年
      "valueType": "ABSOLUTE"
    }
  ],
  "viewpoint": { "label": "总裁视角", "value": "总裁视角" }
}
```

出参：

```plaintext
{
  "success": true, // 调用是否成功
  "code": 200,
  "message": "ok",
  "data": {
    "title": "AI 分析",
    "content": "**订单取消占比最高 · S8 战略客户**，涉及 **0.70 GWh**，占同期全部订单取消电量的 **58.3%**。销售代表 孙倩。\n**订单变更占比最高 · S10 战略客户**，涉及 **0.50 GWh**，占同期全部订单变更电量比重居前。销售代表 李强。",
    "datasets": {
      "line": { // 喂 line-wztfwwhu；占比单位 %
        "slots": {
          "categoryAxis": [{ "identifierCode": "月份", "label": "月份", "fieldType": "Dimension" }],
          "valueAxis": [
            { "identifierCode": "订单取消电量占比", "label": "订单取消电量占比", "fieldType": "Indicator" },
            { "identifierCode": "订单变更电量占比", "label": "订单变更电量占比", "fieldType": "Indicator" }
          ]
        },
        "rows": [
          { "月份": "1月", "订单取消电量占比": { "value": 1.3, "unit": "%", "formatValue": "1.3" }, "订单变更电量占比": { "value": 0.7, "unit": "%", "formatValue": "0.7" } },
          { "月份": "2月", "订单取消电量占比": { "value": 1, "unit": "%", "formatValue": "1.0" }, "订单变更电量占比": { "value": 1.2, "unit": "%", "formatValue": "1.2" } },
          { "月份": "3月", "订单取消电量占比": { "value": 2, "unit": "%", "formatValue": "2.0" }, "订单变更电量占比": { "value": 1.2, "unit": "%", "formatValue": "1.2" } },
          { "月份": "4月", "订单取消电量占比": { "value": 1.4, "unit": "%", "formatValue": "1.4" }, "订单变更电量占比": { "value": 2.3, "unit": "%", "formatValue": "2.3" } },
          { "月份": "5月", "订单取消电量占比": { "value": 2.3, "unit": "%", "formatValue": "2.3" }, "订单变更电量占比": { "value": 1.1, "unit": "%", "formatValue": "1.1" } },
          { "月份": "6月", "订单取消电量占比": { "value": 1.6, "unit": "%", "formatValue": "1.6" }, "订单变更电量占比": { "value": 1.5, "unit": "%", "formatValue": "1.5" } },
          { "月份": "7月", "订单取消电量占比": { "value": 1.9, "unit": "%", "formatValue": "1.9" }, "订单变更电量占比": { "value": 1.6, "unit": "%", "formatValue": "1.6" } },
          { "月份": "8月", "订单取消电量占比": { "value": 2.5, "unit": "%", "formatValue": "2.5" }, "订单变更电量占比": { "value": 2, "unit": "%", "formatValue": "2.0" } },
          { "月份": "9月", "订单取消电量占比": { "value": 1.6, "unit": "%", "formatValue": "1.6" }, "订单变更电量占比": { "value": 1.7, "unit": "%", "formatValue": "1.7" } },
          { "月份": "10月", "订单取消电量占比": { "value": 1.7, "unit": "%", "formatValue": "1.7" }, "订单变更电量占比": { "value": 2.1, "unit": "%", "formatValue": "2.1" } }
        ]
      }
    }
  }
}
```

入参-产品部视角：

```plaintext
{
  "cardId": "order-cancellation-change-trend",
  "componentType": "ai-summary-card",
  // "componentId": "ai-summary-card-0emmir7s",
  // "embedPath": [
  //   {
  //     "containerId": "tab-container-zm9eyxne",
  //     "kind": "tab",
  //     "tabId": "tab-1suxx5hd",
  //     "templateId": "2127642876896837635" // 穿透式问题分析-产品部视角
  //   },
  //   {
  //     "containerId": "ai-risk-analysis-cards-kvlojaq0", // 产品部风险卡宿主
  //     "kind": "template",
  //     "templateId": "2127294667360010241" // 同一明细页
  //   }
  // ],
  "filters": [
    {
      "identifierCode": "YWLN_D044",
      "operator": { "code": "BETWEEN", "type": "DATE" },
      "value": ["2026-01-01", "2026-12-31"],
      "valueType": "ABSOLUTE"
    }
  ],
  "viewpoint": { "label": "产品部视角", "value": "产品部视角" }
}
```

### 2.14计划偏差分析

位置：穿透式分析-交付节点-产销协同风险

示图：

![image.png](https://alidocs.oss-cn-zhangjiakou.aliyuncs.com/res/eonavxLD0jYNjqXx/img/62f03436-3852-411b-9c5b-6a27832f5205.png)

入参-总裁视角：

```plaintext
{
  "cardId": "plan-deviation-summary",
  "componentType": "ai-summary-card", // 组件类型，决定出参 schema
  // "componentId": "ai-summary-card-t0j9y9pq", // 本卡 AI 总结实例 id
  // "embedPath": [ // 相对储小策主画布
  //   {
  //     "containerId": "tab-container-zm9eyxne", // 顶层 Tab
  //     "kind": "tab",
  //     "tabId": "tab-1suxx5hd", // 「穿透式问题分析」
  //     "templateId": "2127598330674642949" // 穿透式问题分析-总裁视角
  //   },
  //   {
  //     "containerId": "ai-risk-analysis-cards-1a6ugwos", // 风险卡宿主
  //     "kind": "template",
  //     "templateId": "2127294667360010241" // 产销协同风险明细页（两视角共用）
  //   }
  // ],
  "filters": [
    {
      "identifierCode": "YWLN_D044", // 年度维度编码
      "operator": {
        "code": "BETWEEN", // 区间
        "type": "DATE" // 日期
      },
      "value": ["2026-01-01", "2026-12-31"], // 2026 全年
      "valueType": "ABSOLUTE" // 绝对日期
    }
  ],
  "viewpoint": {
    "label": "总裁视角", // 视角展示名
    "value": "总裁视角" // 先与 label 同值
  }
}
```

出参：

```plaintext
{
  "success": true,
  "code": 200,
  "message": "ok",
  "data": {
    "title": "AI 分析",
    "content": "1–10 月实际订单累计低于销售预测 **3.3 GWh**。缺口最大的三家客户为 **S1 战略客户**少 1.2 GWh（销售代表 李强）、**S2 战略客户**少 0.9 GWh（销售代表 张伟）、**S3 战略客户**少 0.6 GWh（销售代表 王芳）。",
    "datasets": {
      "pivotTable": { // 喂 pivotTable-9oyqbvqo；电量单位 GWh
        "slots": {
          "columnAxis": [{ "identifierCode": "月份", "label": "月份", "fieldType": "Dimension" }], // 列：月份
          "rowAxis": [ // 行：指标（透视表按指标展开）
            { "identifierCode": "每月销售预测电量", "label": "每月销售预测电量", "fieldType": "Indicator" },
            { "identifierCode": "每月实际订单电量", "label": "每月实际订单电量", "fieldType": "Indicator" },
            { "identifierCode": "差距", "label": "差距", "fieldType": "Indicator" }
          ]
        },
        "rows": [
          { "月份": "1月", "每月销售预测电量": { "value": 4.8, "unit": "GWh", "formatValue": "4.8" }, "每月实际订单电量": { "value": 4.5, "unit": "GWh", "formatValue": "4.5" }, "差距": { "value": -0.3, "unit": "GWh", "formatValue": "-0.3" } },
          { "月份": "2月", "每月销售预测电量": { "value": 4.1, "unit": "GWh", "formatValue": "4.1" }, "每月实际订单电量": { "value": 4.2, "unit": "GWh", "formatValue": "4.2" }, "差距": { "value": 0.1, "unit": "GWh", "formatValue": "+0.1" } },
          { "月份": "3月", "每月销售预测电量": { "value": 5.5, "unit": "GWh", "formatValue": "5.5" }, "每月实际订单电量": { "value": 5, "unit": "GWh", "formatValue": "5.0" }, "差距": { "value": -0.5, "unit": "GWh", "formatValue": "-0.5" } },
          { "月份": "4月", "每月销售预测电量": { "value": 5.8, "unit": "GWh", "formatValue": "5.8" }, "每月实际订单电量": { "value": 5.6, "unit": "GWh", "formatValue": "5.6" }, "差距": { "value": -0.2, "unit": "GWh", "formatValue": "-0.2" } },
          { "月份": "5月", "每月销售预测电量": { "value": 6.3, "unit": "GWh", "formatValue": "6.3" }, "每月实际订单电量": { "value": 6.4, "unit": "GWh", "formatValue": "6.4" }, "差距": { "value": 0.1, "unit": "GWh", "formatValue": "+0.1" } },
          { "月份": "6月", "每月销售预测电量": { "value": 7.2, "unit": "GWh", "formatValue": "7.2" }, "每月实际订单电量": { "value": 6.8, "unit": "GWh", "formatValue": "6.8" }, "差距": { "value": -0.4, "unit": "GWh", "formatValue": "-0.4" } },
          { "月份": "7月", "每月销售预测电量": { "value": 7.8, "unit": "GWh", "formatValue": "7.8" }, "每月实际订单电量": { "value": 7.3, "unit": "GWh", "formatValue": "7.3" }, "差距": { "value": -0.5, "unit": "GWh", "formatValue": "-0.5" } },
          { "月份": "8月", "每月销售预测电量": { "value": 8.3, "unit": "GWh", "formatValue": "8.3" }, "每月实际订单电量": { "value": 8.5, "unit": "GWh", "formatValue": "8.5" }, "差距": { "value": 0.2, "unit": "GWh", "formatValue": "+0.2" } },
          { "月份": "9月", "每月销售预测电量": { "value": 8.8, "unit": "GWh", "formatValue": "8.8" }, "每月实际订单电量": { "value": 8.2, "unit": "GWh", "formatValue": "8.2" }, "差距": { "value": -0.6, "unit": "GWh", "formatValue": "-0.6" } },
          { "月份": "10月", "每月销售预测电量": { "value": 12, "unit": "GWh", "formatValue": "12.0" }, "每月实际订单电量": { "value": 10.8, "unit": "GWh", "formatValue": "10.8" }, "差距": { "value": -1.2, "unit": "GWh", "formatValue": "-1.2" } }
        ]
      }
    }
  }
}
```

入参-产品部视角：

```plaintext
{
  "cardId": "plan-deviation-summary",
  "componentType": "ai-summary-card", // 组件类型，决定出参 schema
  // "componentId": "ai-summary-card-t0j9y9pq", // 本卡 AI 总结实例 id
  // "embedPath": [ // 相对储小策主画布
  //   {
  //     "containerId": "tab-container-zm9eyxne", // 顶层 Tab
  //     "kind": "tab",
  //     "tabId": "tab-1suxx5hd", // 「穿透式问题分析」
  //     "templateId": "2127642876896837635" // 穿透式问题分析-产品部视角
  //   },
  //   {
  //     "containerId": "ai-risk-analysis-cards-kvlojaq0", // 产品部风险卡宿主
  //     "kind": "template",
  //     "templateId": "2127294667360010241" // 产销协同风险明细页（两视角共用）
  //   }
  // ],
  "filters": [
    {
      "identifierCode": "YWLN_D044", // 年度维度编码
      "operator": {
        "code": "BETWEEN", // 区间
        "type": "DATE" // 日期
      },
      "value": ["2026-01-01", "2026-12-31"], // 2026 全年
      "valueType": "ABSOLUTE" // 绝对日期
    }
  ],
  "viewpoint": {
    "label": "产品部视角", // 视角展示名
    "value": "产品部视角" // 先与 label 同值
  }
}
```

### 2.15产能偏差分析

位置：穿透式分析-交付节点-产销协同风险

示图：

![image.png](https://alidocs.oss-cn-zhangjiakou.aliyuncs.com/res/eonavxLD0jYNjqXx/img/9394be87-fa31-4343-b063-80305b9e72e0.png)

入参-总裁视角：

```plaintext
{
  "cardId": "capacity-deviation-summary",
  "componentType": "ai-summary-card", // 组件类型，决定出参 schema
  // "componentId": "ai-summary-card-jv7qvbn8", // 本卡 AI 总结实例 id
  // "embedPath": [ // 相对储小策主画布
  //   {
  //     "containerId": "tab-container-zm9eyxne", // 顶层 Tab
  //     "kind": "tab",
  //     "tabId": "tab-1suxx5hd", // 「穿透式问题分析」
  //     "templateId": "2127598330674642949" // 穿透式问题分析-总裁视角
  //   },
  //   {
  //     "containerId": "ai-risk-analysis-cards-1a6ugwos", // 风险卡宿主
  //     "kind": "template",
  //     "templateId": "2127294667360010241" // 产销协同风险明细页（两视角共用）
  //   }
  // ],
  "filters": [
    {
      "identifierCode": "YWLN_D044", // 年度维度编码
      "operator": {
        "code": "BETWEEN", // 区间
        "type": "DATE" // 日期
      },
      "value": ["2026-01-01", "2026-12-31"], // 2026 全年
      "valueType": "ABSOLUTE" // 绝对日期
    }
  ],
  "viewpoint": {
    "label": "总裁视角", // 视角展示名
    "value": "总裁视角" // 先与 label 同值
  }
}
```

出参：

```plaintext
{
  "success": true, // 是否成功
  "code": 200, // 成功码
  "message": "ok", // 提示文案
  "data": {
    "title": "AI 分析", // 卡片标题
    "content": "1–10 月产能分配累计低于销售预测 **2.8 GWh**。**国际电力产品部**受影响最大，累计产能缺口 **1.5 GWh**。当前销售额达成率 **53.4%**（39／73 亿元）。",
    "datasets": {
      "pivotTable": { // 喂 pivotTable-vvyazvxv；sourceType=ai；指标须带 fieldType=Indicator
        "slots": {
          "columnAxis": [
            { "identifierCode": "月份", "label": "月份", "fieldType": "Dimension" }
          ],
          "rowAxis": [
            { "identifierCode": "每月销售预测电量", "label": "每月销售预测电量", "fieldType": "Indicator" },
            { "identifierCode": "每月产能分配电量", "label": "每月产能分配电量", "fieldType": "Indicator" },
            { "identifierCode": "差距", "label": "差距", "fieldType": "Indicator" }
          ]
        },
        "rows": [
          { "月份": "1月", "每月销售预测电量": { "formatValue": "4.8", "unit": "GWh", "value": 4.8 }, "每月产能分配电量": { "formatValue": "4.5", "unit": "GWh", "value": 4.5 }, "差距": { "formatValue": "-0.3", "unit": "GWh", "value": -0.3 } },
          { "月份": "2月", "每月销售预测电量": { "formatValue": "4.1", "unit": "GWh", "value": 4.1 }, "每月产能分配电量": { "formatValue": "4.4", "unit": "GWh", "value": 4.4 }, "差距": { "formatValue": "+0.3", "unit": "GWh", "value": 0.3 } },
          { "月份": "3月", "每月销售预测电量": { "formatValue": "5.5", "unit": "GWh", "value": 5.5 }, "每月产能分配电量": { "formatValue": "5.2", "unit": "GWh", "value": 5.2 }, "差距": { "formatValue": "-0.3", "unit": "GWh", "value": -0.3 } },
          { "月份": "4月", "每月销售预测电量": { "formatValue": "5.8", "unit": "GWh", "value": 5.8 }, "每月产能分配电量": { "formatValue": "5.9", "unit": "GWh", "value": 5.9 }, "差距": { "formatValue": "+0.1", "unit": "GWh", "value": 0.1 } },
          { "月份": "5月", "每月销售预测电量": { "formatValue": "6.3", "unit": "GWh", "value": 6.3 }, "每月产能分配电量": { "formatValue": "6.1", "unit": "GWh", "value": 6.1 }, "差距": { "formatValue": "-0.2", "unit": "GWh", "value": -0.2 } },
          { "月份": "6月", "每月销售预测电量": { "formatValue": "7.2", "unit": "GWh", "value": 7.2 }, "每月产能分配电量": { "formatValue": "6.9", "unit": "GWh", "value": 6.9 }, "差距": { "formatValue": "-0.3", "unit": "GWh", "value": -0.3 } },
          { "月份": "7月", "每月销售预测电量": { "formatValue": "7.8", "unit": "GWh", "value": 7.8 }, "每月产能分配电量": { "formatValue": "7.2", "unit": "GWh", "value": 7.2 }, "差距": { "formatValue": "-0.6", "unit": "GWh", "value": -0.6 } },
          { "月份": "8月", "每月销售预测电量": { "formatValue": "8.3", "unit": "GWh", "value": 8.3 }, "每月产能分配电量": { "formatValue": "8.4", "unit": "GWh", "value": 8.4 }, "差距": { "formatValue": "+0.1", "unit": "GWh", "value": 0.1 } },
          { "月份": "9月", "每月销售预测电量": { "formatValue": "8.8", "unit": "GWh", "value": 8.8 }, "每月产能分配电量": { "formatValue": "8.1", "unit": "GWh", "value": 8.1 }, "差距": { "formatValue": "-0.7", "unit": "GWh", "value": -0.7 } },
          { "月份": "10月", "每月销售预测电量": { "formatValue": "12.0", "unit": "GWh", "value": 12 }, "每月产能分配电量": { "formatValue": "11.1", "unit": "GWh", "value": 11.1 }, "差距": { "formatValue": "-0.9", "unit": "GWh", "value": -0.9 } }
        ]
      }
    }
  }
}
```

入参-产品部视角：

```plaintext
{
  "cardId": "capacity-deviation-summary",
  "componentType": "ai-summary-card", // 组件类型，决定出参 schema
  // "componentId": "ai-summary-card-jv7qvbn8", // 本卡 AI 总结实例 id
  // "embedPath": [ // 相对储小策主画布
  //   {
  //     "containerId": "tab-container-zm9eyxne", // 顶层 Tab
  //     "kind": "tab",
  //     "tabId": "tab-1suxx5hd", // 「穿透式问题分析」
  //     "templateId": "2127642876896837635" // 穿透式问题分析-产品部视角
  //   },
  //   {
  //     "containerId": "ai-risk-analysis-cards-kvlojaq0", // 产品部风险卡宿主
  //     "kind": "template",
  //     "templateId": "2127294667360010241" // 产销协同风险明细页（两视角共用）
  //   }
  // ],
  "filters": [
    {
      "identifierCode": "YWLN_D044", // 年度维度编码
      "operator": {
        "code": "BETWEEN", // 区间
        "type": "DATE" // 日期
      },
      "value": ["2026-01-01", "2026-12-31"], // 2026 全年
      "valueType": "ABSOLUTE" // 绝对日期
    }
  ],
  "viewpoint": {
    "label": "产品部视角", // 视角展示名
    "value": "产品部视角" // 先与 label 同值
  }
}
```

### 2.16生产偏差分析

位置：穿透式分析-交付节点-产销协同风险

示图：

![image.png](https://alidocs.oss-cn-zhangjiakou.aliyuncs.com/res/eonavxLD0jYNjqXx/img/bc2f1138-51c0-49f8-9802-7b804457c39d.png)

入参-总裁视角：

```plaintext
{
  "cardId": "production-deviation-summary",
  "componentType": "ai-summary-card", // 组件类型，决定出参 schema
  // "componentId": "ai-summary-card-8u14wrtn", // 本卡 AI 总结实例 id
  // "embedPath": [ // 相对储小策主画布
  //   {
  //     "containerId": "tab-container-zm9eyxne", // 顶层 Tab
  //     "kind": "tab",
  //     "tabId": "tab-1suxx5hd", // 「穿透式问题分析」
  //     "templateId": "2127598330674642949" // 穿透式问题分析-总裁视角
  //   },
  //   {
  //     "containerId": "ai-risk-analysis-cards-1a6ugwos", // 风险卡宿主
  //     "kind": "template",
  //     "templateId": "2127294667360010241" // 产销协同风险明细页（两视角共用）
  //   }
  // ],
  "filters": [
    {
      "identifierCode": "YWLN_D044", // 年度维度编码
      "operator": {
        "code": "BETWEEN", // 区间
        "type": "DATE" // 日期
      },
      "value": ["2026-01-01", "2026-12-31"], // 2026 全年
      "valueType": "ABSOLUTE" // 绝对日期
    }
  ],
  "viewpoint": {
    "label": "总裁视角", // 视角展示名
    "value": "总裁视角" // 先与 label 同值
  }
}
```

出参：

```plaintext
{
  "success": true, // 是否成功
  "code": 200, // 成功码
  "message": "ok", // 提示文案
  "data": {
    "title": "AI 分析", // 卡片标题
    "content": "1–10 月实际发货 **54.60 GWh**，比承诺少 **0.93 GWh**。按累计计划外发货偏差的绝对值排序，前三个型号合计影响 **2.24 GWh**。\n**计划外增产** · **MB31** 发货增加 0.62 GWh。\n**计划外减产** · **MB56** 发货减少 0.88 GWh、**LF668** 发货减少 0.74 GWh。",
    "datasets": {
      "pivotTable": { // 喂 pivotTable-7wowrqu3；sourceType=ai；指标须带 fieldType=Indicator
        "slots": {
          "columnAxis": [
            { "identifierCode": "月份", "label": "月份", "fieldType": "Dimension" }
          ],
          "rowAxis": [
            { "identifierCode": "每月总承诺发货电量", "label": "每月总承诺发货电量", "fieldType": "Indicator" },
            { "identifierCode": "每月实际总发货电量", "label": "每月实际总发货电量", "fieldType": "Indicator" },
            { "identifierCode": "偏差", "label": "偏差", "fieldType": "Indicator" }
          ]
        },
        "rows": [
          { "月份": "1月", "每月总承诺发货电量": { "formatValue": "4.42", "unit": "GWh", "value": 4.42 }, "每月实际总发货电量": { "formatValue": "4.42", "unit": "GWh", "value": 4.42 }, "偏差": { "formatValue": "0.00", "unit": "GWh", "value": 0 } },
          { "月份": "2月", "每月总承诺发货电量": { "formatValue": "3.55", "unit": "GWh", "value": 3.55 }, "每月实际总发货电量": { "formatValue": "3.59", "unit": "GWh", "value": 3.59 }, "偏差": { "formatValue": "+0.04", "unit": "GWh", "value": 0.04 } },
          { "月份": "3月", "每月总承诺发货电量": { "formatValue": "5.96", "unit": "GWh", "value": 5.96 }, "每月实际总发货电量": { "formatValue": "5.79", "unit": "GWh", "value": 5.79 }, "偏差": { "formatValue": "-0.17", "unit": "GWh", "value": -0.17 } },
          { "月份": "4月", "每月总承诺发货电量": { "formatValue": "6.01", "unit": "GWh", "value": 6.01 }, "每月实际总发货电量": { "formatValue": "6.08", "unit": "GWh", "value": 6.08 }, "偏差": { "formatValue": "+0.07", "unit": "GWh", "value": 0.07 } },
          { "月份": "5月", "每月总承诺发货电量": { "formatValue": "5.86", "unit": "GWh", "value": 5.86 }, "每月实际总发货电量": { "formatValue": "5.79", "unit": "GWh", "value": 5.79 }, "偏差": { "formatValue": "-0.07", "unit": "GWh", "value": -0.07 } },
          { "月份": "6月", "每月总承诺发货电量": { "formatValue": "7.22", "unit": "GWh", "value": 7.22 }, "每月实际总发货电量": { "formatValue": "6.93", "unit": "GWh", "value": 6.93 }, "偏差": { "formatValue": "-0.29", "unit": "GWh", "value": -0.29 } },
          { "月份": "7月", "每月总承诺发货电量": { "formatValue": "5.64", "unit": "GWh", "value": 5.64 }, "每月实际总发货电量": { "formatValue": "5.65", "unit": "GWh", "value": 5.65 }, "偏差": { "formatValue": "+0.01", "unit": "GWh", "value": 0.01 } },
          { "月份": "8月", "每月总承诺发货电量": { "formatValue": "7.69", "unit": "GWh", "value": 7.69 }, "每月实际总发货电量": { "formatValue": "7.56", "unit": "GWh", "value": 7.56 }, "偏差": { "formatValue": "-0.13", "unit": "GWh", "value": -0.13 } },
          { "月份": "9月", "每月总承诺发货电量": { "formatValue": "7.60", "unit": "GWh", "value": 7.6 }, "每月实际总发货电量": { "formatValue": "7.36", "unit": "GWh", "value": 7.36 }, "偏差": { "formatValue": "-0.24", "unit": "GWh", "value": -0.24 } },
          { "月份": "10月", "每月总承诺发货电量": { "formatValue": "1.58", "unit": "GWh", "value": 1.58 }, "每月实际总发货电量": { "formatValue": "1.43", "unit": "GWh", "value": 1.43 }, "偏差": { "formatValue": "-0.15", "unit": "GWh", "value": -0.15 } }
        ]
      }
    }
  }
}
```

入参-产品部视角：

```plaintext
{
  "cardId": "production-deviation-summary",
  "componentType": "ai-summary-card", // 组件类型，决定出参 schema
  // "componentId": "ai-summary-card-8u14wrtn", // 本卡 AI 总结实例 id
  // "embedPath": [ // 相对储小策主画布
  //   {
  //     "containerId": "tab-container-zm9eyxne", // 顶层 Tab
  //     "kind": "tab",
  //     "tabId": "tab-1suxx5hd", // 「穿透式问题分析」
  //     "templateId": "2127642876896837635" // 穿透式问题分析-产品部视角
  //   },
  //   {
  //     "containerId": "ai-risk-analysis-cards-kvlojaq0", // 产品部风险卡宿主
  //     "kind": "template",
  //     "templateId": "2127294667360010241" // 产销协同风险明细页（两视角共用）
  //   }
  // ],
  "filters": [
    {
      "identifierCode": "YWLN_D044", // 年度维度编码
      "operator": {
        "code": "BETWEEN", // 区间
        "type": "DATE" // 日期
      },
      "value": ["2026-01-01", "2026-12-31"], // 2026 全年
      "valueType": "ABSOLUTE" // 绝对日期
    }
  ],
  "viewpoint": {
    "label": "产品部视角", // 视角展示名
    "value": "产品部视角" // 先与 label 同值
  }
}
```

### 2.17 TOP5 订单明细

位置：穿透式分析-交付节点-输入确认风险

示图：

![image.png](https://alidocs.oss-cn-zhangjiakou.aliyuncs.com/res/eonavxLD0jYNjqXx/img/aee27b91-5bd7-42ce-b68b-034722336db1.png)

入参-总裁视角：

```plaintext
{
  "cardId": "top5-pending-orders-summary",
  "componentType": "ai-summary-card", // 组件类型，决定出参 schema
  // "componentId": "ai-summary-card-zv7xq1m5", // 已签合同未形成订单 AI 卡
  // "embedPath": [ // 相对储小策主画布
  //   {
  //     "containerId": "tab-container-zm9eyxne", // 顶层 Tab
  //     "kind": "tab",
  //     "tabId": "tab-1suxx5hd", // 「穿透式问题分析」
  //     "templateId": "2127598330674642949" // 穿透式问题分析-总裁视角
  //   },
  //   {
  //     "containerId": "ai-risk-analysis-cards-1a6ugwos", // 风险卡宿主
  //     "kind": "template",
  //     "templateId": "2127294779075297281" // 收入确认风险明细页（两视角共用）
  //   }
  // ],
  "filters": [
    {
      "identifierCode": "YWLN_D044", // 年度维度编码
      "operator": {
        "code": "BETWEEN", // 区间
        "type": "DATE" // 日期
      },
      "value": ["2026-01-01", "2026-12-31"], // 2026 全年
      "valueType": "ABSOLUTE" // 绝对日期
    }
  ],
  "viewpoint": {
    "label": "总裁视角", // 视角展示名
    "value": "总裁视角" // 先与 label 同值
  }
}
```

出参：

```plaintext
{
  "success": true, // 是否成功
  "code": 200, // 成功码
  "message": "ok", // 提示文案
  "data": {
    "title": "AI 分析", // 卡片标题
    "content": "6 份已签合同尚待建单，合计 **0.74 GWh**，平均停留 **27.0 天**。\n其中，已签满30天仍未下单 **3份**，涉及 **0.50 GWh／1.75亿元**；其余未满30天，不计入长期未下单。\n**超过平均周期且滞留最久的 TOP3**\n**S2 战略客户**的「海外直流侧储能 PACK」滞留 45 天，涉及 0.22 GWh。\n**S4 战略客户**的「数据中心备电项目」滞留 36 天，涉及 0.16 GWh。\n**K1 重点客户**的「独立储能电站电芯」滞留 30 天，涉及 0.12 GWh。",
    "datasets": {
      "table": { // 喂 table-64d2744g（TOP5 订单明细）；sourceType=ai
        "slots": {
          "tableFields": [
            { "identifierCode": "订单编号", "label": "订单编号", "fieldType": "Dimension" },
            { "identifierCode": "客户", "label": "客户", "fieldType": "Dimension" },
            { "identifierCode": "订单名称", "label": "订单名称", "fieldType": "Dimension" },
            { "identifierCode": "区域", "label": "区域", "fieldType": "Dimension" },
            { "identifierCode": "应用领域", "label": "应用领域", "fieldType": "Dimension" },
            { "identifierCode": "产品类型", "label": "产品类型", "fieldType": "Dimension" },
            { "identifierCode": "电芯型号", "label": "电芯型号", "fieldType": "Dimension" },
            { "identifierCode": "电量（GWh）", "label": "电量（GWh）", "fieldType": "Indicator" },
            { "identifierCode": "销售代表", "label": "销售代表", "fieldType": "Dimension" },
            { "identifierCode": "周期", "label": "周期", "fieldType": "Dimension" }
          ]
        },
        "rows": [
          { "订单编号": "DJ-2509-001", "客户": "S2 战略客户", "订单名称": "海外直流侧储能 PACK", "区域": "国外", "应用领域": "电力储能", "产品类型": "PACK", "电芯型号": "MB56", "电量（GWh）": { "formatValue": "0.22", "unit": "GWh", "value": 0.22 }, "销售代表": "张伟", "周期": "45 天" },
          { "订单编号": "DJ-2509-002", "客户": "S4 战略客户", "订单名称": "数据中心备电项目", "区域": "国内", "应用领域": "数据中心储能", "产品类型": "PACK", "电芯型号": "MB31", "电量（GWh）": { "formatValue": "0.16", "unit": "GWh", "value": 0.16 }, "销售代表": "赵磊", "周期": "36 天" },
          { "订单编号": "DJ-2509-003", "客户": "K1 重点客户", "订单名称": "独立储能电站电芯", "区域": "国内", "应用领域": "电力储能", "产品类型": "电芯", "电芯型号": "LF668", "电量（GWh）": { "formatValue": "0.12", "unit": "GWh", "value": 0.12 }, "销售代表": "李强", "周期": "30 天" },
          { "订单编号": "DJ-2510-001", "客户": "S3 战略客户", "订单名称": "园区储能柜项目", "区域": "国内", "应用领域": "工商业储能", "产品类型": "PACK", "电芯型号": "LF100", "电量（GWh）": { "formatValue": "0.10", "unit": "GWh", "value": 0.1 }, "销售代表": "王芳", "周期": "24 天" },
          { "订单编号": "DJ-2510-002", "客户": "K2 重点客户", "订单名称": "海外基站备电电芯", "区域": "国外", "应用领域": "通信储能", "产品类型": "电芯", "电芯型号": "MB31", "电量（GWh）": { "formatValue": "0.08", "unit": "GWh", "value": 0.08 }, "销售代表": "张伟", "周期": "16 天" }
        ]
      }
    }
  }
}
```

入参-产品部视角：

```plaintext
{
  "cardId": "top5-pending-orders-summary",
  "componentType": "ai-summary-card", // 组件类型，决定出参 schema
  // "componentId": "ai-summary-card-zv7xq1m5", // 已签合同未形成订单 AI 卡
  // "embedPath": [ // 相对储小策主画布
  //   {
  //     "containerId": "tab-container-zm9eyxne", // 顶层 Tab
  //     "kind": "tab",
  //     "tabId": "tab-1suxx5hd", // 「穿透式问题分析」
  //     "templateId": "2127598330674642949" // 穿透式问题分析-总裁视角
  //   },
  //   {
  //     "containerId": "ai-risk-analysis-cards-1a6ugwos", // 风险卡宿主
  //     "kind": "template",
  //     "templateId": "2127294779075297281" // 收入确认风险明细页（两视角共用）
  //   }
  // ],
  "filters": [
    {
      "identifierCode": "YWLN_D044", // 年度维度编码
      "operator": {
        "code": "BETWEEN", // 区间
        "type": "DATE" // 日期
      },
      "value": ["2026-01-01", "2026-12-31"], // 2026 全年
      "valueType": "ABSOLUTE" // 绝对日期
    }
  ],
  "viewpoint": {
    "label": "产品部视角", // 视角展示名
    "value": "产品部视角" // 先与 label 同值
  }
}
```

## 3.AI获取列表数据

### 3.1商机转化风险明细分析

位置：穿透式分析-商机节点-商机转化风险

示图：![image.png](https://alidocs.oss-cn-zhangjiakou.aliyuncs.com/res/eonavxLD0jYNjqXx/img/107f4dac-4143-4543-aae1-9414ff98f121.png)

入参-总裁视角：

```plaintext
{
  "cardId": "opportunity-conversion-details",
  "componentType": "table", // 组件类型；自取表为 table，决定出参 schema
  // "componentId": "table-conversion-stage", // 转化明细表实例 id（占位，上画布后替换）
  // "embedPath": [ // 相对储小策主画布
  //   {
  //     "containerId": "tab-container-zm9eyxne", // 顶层 Tab
  //     "kind": "tab",
  //     "tabId": "tab-1suxx5hd", // 「穿透式问题分析」
  //     "templateId": "2127598330674642949" // 穿透式问题分析-总裁视角
  //   },
  //   {
  //     "containerId": "ai-risk-analysis-cards-1a6ugwos", // 风险卡宿主
  //     "kind": "template",
  //     "templateId": "2127294888000000001" // 商机转化风险明细页（两视角共用，占位）
  //   }
  // ],
  "filters": [
    {
      "identifierCode": "YWLN_D044", // 年度维度编码
      "operator": {
        "code": "BETWEEN", // 区间
        "type": "DATE" // 日期
      },
      "value": ["2026-01-01", "2026-12-31"], // 2026 全年
      "valueType": "ABSOLUTE" // 绝对日期
    }
  ],
  "viewpoint": {
    "label": "总裁视角", // 视角展示名
    "value": "总裁视角" // 先与 label 同值
  }
}
```

出参：

```plaintext
{
  "success": true, // 是否成功
  "code": 200, // 成功码
  "message": "ok", // 提示文案
  "data": {
    "slots": {
      "tableFields": [ // 列定义；自取表写入 setAiFeedSlots
        {
          "identifierCode": "阶段", // 列编码，与 rows 字段名一致
          "label": "阶段", // 表头展示名
          "fieldType": "Dimension" // 维度
        },
        {
          "identifierCode": "平均周期",
          "label": "平均周期",
          "fieldType": "Dimension"
        },
        {
          "identifierCode": "超期情况",
          "label": "超期情况",
          "fieldType": "Dimension"
        },
        {
          "identifierCode": "详情",
          "label": "详情",
          "fieldType": "Dimension"
        }
      ]
    },
    "rows": [ // 表体行；顺序即展示顺序
      {
        "阶段": "商机获取",
        "平均周期": "39 天",
        "超期情况": "本阶段未完成 20.0 GWh，其中 5.0 GWh 严重超期。",
        "详情": "滞留在【创建／更新销售预测】的商机涉及 12.00 GWh，占本阶段未完成电量 20.00 GWh 的 60.0%（超过50%）。受影响客户 TOP3：客户A（4.50 GWh）、客户B（3.80 GWh）、客户C（3.70 GWh）"
      },
      {
        "阶段": "技术交流",
        "平均周期": "7 天",
        "超期情况": "本阶段未完成 24.3 GWh，其中 3.8 GWh 严重超期。",
        "详情": "滞留在【送样评审】的商机涉及 13.61 GWh，占本阶段未完成电量 24.30 GWh 的 56.0%（超过50%）。受影响客户 TOP3：S6 战略客户（5.20 GWh）、K1 重点客户（4.40 GWh）、S4 战略客户（4.01 GWh）"
      },
      {
        "阶段": "方案推动",
        "平均周期": "24 天",
        "超期情况": "本阶段未完成 21.7 GWh，其中 3.5 GWh 严重超期。",
        "详情": "滞留在【质保协议】的商机涉及 13.45 GWh，占本阶段未完成电量 21.70 GWh 的 62.0%（超过50%）。受影响客户 TOP3：S3 战略客户（5.10 GWh）、K2 重点客户（4.20 GWh）、K3 重点客户（4.15 GWh）"
      },
      {
        "阶段": "报价",
        "平均周期": "7 天",
        "超期情况": "5.6 GWh 报价超过 7 天",
        "详情": "受影响客户 TOP3：K2 重点客户（1.50 GWh）、S6 战略客户（1.20 GWh）、K1 重点客户（1.00 GWh）"
      },
      {
        "阶段": "投标",
        "平均周期": "18 天",
        "超期情况": "5.2 GWh 丢标或弃标",
        "详情": "受影响客户 TOP3：S1 战略客户（1.40 GWh）、国际电力标段（1.10 GWh）、S3 战略客户（0.90 GWh）"
      },
      {
        "阶段": "合同签订",
        "平均周期": "27 天",
        "超期情况": "20.0 GWh 已中标待签，其中 14.0 GWh 逾期、3.0 GWh 临期",
        "详情": "受影响客户 TOP3：客户A（7.50 GWh）、客户C（5.00 GWh）、客户B（4.50 GWh）"
      }
    ]
  }
}
```

入参-产品部视角：

```plaintext
{
  "cardId": "opportunity-conversion-details",
  "componentType": "table", // 组件类型；自取表为 table，决定出参 schema
  // "componentId": "table-conversion-stage", // 转化明细表实例 id（占位，上画布后替换）
  // "embedPath": [ // 相对储小策主画布
  //   {
  //     "containerId": "tab-container-zm9eyxne", // 顶层 Tab
  //     "kind": "tab",
  //     "tabId": "tab-1suxx5hd", // 「穿透式问题分析」
  //     "templateId": "2127642876896837635" // 穿透式问题分析-产品部视角
  //   },
  //   {
  //     "containerId": "ai-risk-analysis-cards-kvlojaq0", // 产品部风险卡宿主
  //     "kind": "template",
  //     "templateId": "2127294888000000001" // 商机转化风险明细页（两视角共用，占位）
  //   }
  // ],
  "filters": [
    {
      "identifierCode": "YWLN_D044", // 年度维度编码
      "operator": {
        "code": "BETWEEN", // 区间
        "type": "DATE" // 日期
      },
      "value": ["2026-01-01", "2026-12-31"], // 2026 全年
      "valueType": "ABSOLUTE" // 绝对日期
    }
  ],
  "viewpoint": {
    "label": "产品部视角", // 视角展示名
    "value": "产品部视角" // 先与 label 同值
  }
}
```

### 3.2商机流失风险明细分析

位置：穿透式分析-商机节点-商机转化风险

示图：![image.png](https://alidocs.oss-cn-zhangjiakou.aliyuncs.com/res/eonavxLD0jYNjqXx/img/c50c4fdc-8d0a-4044-a869-112730d5f34a.png)

入参-总裁视角：

```plaintext
{
  "cardId": "opportunity-loss-details",
  "componentType": "table", // 组件类型；自取表为 table，决定出参 schema
  // "componentId": "table-conversion-loss", // 流失明细表实例 id（占位，上画布后替换）
  // "embedPath": [ // 相对储小策主画布
  //   {
  //     "containerId": "tab-container-zm9eyxne", // 顶层 Tab
  //     "kind": "tab",
  //     "tabId": "tab-1suxx5hd", // 「穿透式问题分析」
  //     "templateId": "2127598330674642949" // 穿透式问题分析-总裁视角
  //   },
  //   {
  //     "containerId": "ai-risk-analysis-cards-1a6ugwos", // 风险卡宿主
  //     "kind": "template",
  //     "templateId": "2127294888000000001" // 商机转化风险明细页（两视角共用，占位）
  //   }
  // ],
  "filters": [
    {
      "identifierCode": "YWLN_D044", // 年度维度编码
      "operator": {
        "code": "BETWEEN", // 区间
        "type": "DATE" // 日期
      },
      "value": ["2026-01-01", "2026-12-31"], // 2026 全年
      "valueType": "ABSOLUTE" // 绝对日期
    }
  ],
  "viewpoint": {
    "label": "总裁视角", // 视角展示名
    "value": "总裁视角" // 先与 label 同值
  }
}
```

出参：

```plaintext
{
  "success": true, // 是否成功
  "code": 200, // 成功码
  "message": "ok", // 提示文案
  "data": {
    "slots": {
      "tableFields": [ // 列定义；自取表写入 setAiFeedSlots
        {
          "identifierCode": "丢单时所在阶段", // 列编码，与 rows 字段名一致
          "label": "丢单时所在阶段", // 表头展示名
          "fieldType": "Dimension" // 维度
        },
        {
          "identifierCode": "流失电量",
          "label": "流失电量",
          "fieldType": "Indicator" // 指标；可用 { formatValue, unit, value }
        },
        {
          "identifierCode": "详情",
          "label": "详情",
          "fieldType": "Dimension"
        },
        {
          "identifierCode": "丢单原因",
          "label": "丢单原因",
          "fieldType": "Dimension"
        }
      ]
    },
    "rows": [ // 表体行；每笔商机按转为丢单时所在阶段计入一次
      {
        "丢单时所在阶段": "商机获取",
        "流失电量": {
          "formatValue": "1.00", // 展示值
          "unit": "GWh", // 单位
          "value": 1.0 // 数值
        },
        "详情": "受影响客户 TOP3：S2 战略客户（0.50 GWh）、S12 战略客户（0.31 GWh）、K5 重点客户（0.19 GWh）",
        "丢单原因": "其他（0.61 GWh）、立项不通过（0.39 GWh）"
      },
      {
        "丢单时所在阶段": "技术交流",
        "流失电量": {
          "formatValue": "0.77",
          "unit": "GWh",
          "value": 0.77
        },
        "详情": "受影响客户 TOP3：S6 战略客户（0.36 GWh）、K1 重点客户（0.27 GWh）、S4 战略客户（0.14 GWh）",
        "丢单原因": "产品性能原因（0.50 GWh）、其他（0.27 GWh）"
      },
      {
        "丢单时所在阶段": "报价",
        "流失电量": {
          "formatValue": "0.83",
          "unit": "GWh",
          "value": 0.83
        },
        "详情": "受影响客户 TOP3：K2 重点客户（0.40 GWh）、S3 战略客户（0.26 GWh）、K4 重点客户（0.17 GWh）",
        "丢单原因": "价格原因（0.83 GWh）"
      },
      {
        "丢单时所在阶段": "方案推动",
        "流失电量": {
          "formatValue": "0.71",
          "unit": "GWh",
          "value": 0.71
        },
        "详情": "受影响客户 TOP3：S3 战略客户（0.33 GWh）、K2 重点客户（0.23 GWh）、K3 重点客户（0.15 GWh）",
        "丢单原因": "质保原因（0.48 GWh）、其他（0.23 GWh）"
      },
      {
        "丢单时所在阶段": "合同签订",
        "流失电量": {
          "formatValue": "0.56",
          "unit": "GWh",
          "value": 0.56
        },
        "详情": "受影响客户 TOP3：S4 战略客户（0.26 GWh）、K2 重点客户（0.20 GWh）、K9 重点客户（0.10 GWh）",
        "丢单原因": "其他（0.56 GWh）"
      },
      {
        "丢单时所在阶段": "批量交付",
        "流失电量": {
          "formatValue": "0.44",
          "unit": "GWh",
          "value": 0.44
        },
        "详情": "受影响客户 TOP3：S5 战略客户（0.23 GWh）、K7 重点客户（0.12 GWh）、K6 重点客户（0.09 GWh）",
        "丢单原因": "交付原因（0.32 GWh）、其他（0.12 GWh）"
      }
    ]
  }
}
```

入参-产品部视角：

```plaintext
{
  "cardId": "opportunity-loss-details",
  "componentType": "table", // 组件类型；自取表为 table，决定出参 schema
  // "componentId": "table-conversion-loss", // 流失明细表实例 id（占位，上画布后替换）
  // "embedPath": [ // 相对储小策主画布
  //   {
  //     "containerId": "tab-container-zm9eyxne", // 顶层 Tab
  //     "kind": "tab",
  //     "tabId": "tab-1suxx5hd", // 「穿透式问题分析」
  //     "templateId": "2127598330674642949" // 穿透式问题分析-总裁视角
  //   },
  //   {
  //     "containerId": "ai-risk-analysis-cards-1a6ugwos", // 风险卡宿主
  //     "kind": "template",
  //     "templateId": "2127294888000000001" // 商机转化风险明细页（两视角共用，占位）
  //   }
  // ],
  "filters": [
    {
      "identifierCode": "YWLN_D044", // 年度维度编码
      "operator": {
        "code": "BETWEEN", // 区间
        "type": "DATE" // 日期
      },
      "value": ["2026-01-01", "2026-12-31"], // 2026 全年
      "valueType": "ABSOLUTE" // 绝对日期
    }
  ],
  "viewpoint": {
    "label": "产品部视角", // 视角展示名
    "value": "产品部视角" // 先与 label 同值
  }
}
```

### 3.3收入确认风险明细分析

位置：穿透式分析-交付节点-收入确认风险

示图：![image.png](https://alidocs.oss-cn-zhangjiakou.aliyuncs.com/res/eonavxLD0jYNjqXx/img/d4e70072-3b0b-4b04-904b-2d06b923073e.png)

入参-总裁视角：

出参：

入参-产品部视角：

## 4.AI风险洞察卡片组-根因分析卡片？？

### 4.1增长风险

注：每张卡片下面还需要产品补充原型，这里输入还不全。

位置：经营看板--基于经营偏差，重点关注 5 类风险--跳转到分析详情--增长风险--AI风险洞察卡片组

示图：![image.png](https://alidocs.oss-cn-zhangjiakou.aliyuncs.com/res/eonavxLD0jYNjqXx/img/f4e2db03-783e-4d38-a138-efdf44580b57.png)

入参（总裁视角和产品部视角只有viewpoint不一样）：

```plaintext
{
  "cardId": "growth-insight",
  "componentType": "ai-risk-insight-cards", // 组件类型，出参为竖卡 items[]
  // "componentId": "ai-risk-insight-cards-1wsipkbx", // 组件实例 id
  // "embedPath": [], // 组件放置路径；该发布看板顶层为空数组 []
  "filters": [
    {
      "identifierCode": "YWLN_D044", // 年度维度编码
      "operator": {
        "code": "BETWEEN", // 区间
        "type": "DATE" // 日期
      },
      "value": ["2025-01-01", "2025-12-31"], // 2025 全年
      "valueType": "ABSOLUTE" // 绝对日期
    }
  ],
  "viewpoint": {
    "label": "总裁视角", // 视角展示名
    "value": "总裁视角" // 先与 label 同值
  }
}
```

出参：

```plaintext
{
  "success": true, // 是否成功
  "code": 200, // 成功码
  "message": "ok", // 提示文案
  "data": {
    "items": [ // 竖向叠卡，张数由 AI 决定
      {
        "id": "market", // 稳定 key
        "title": "【市场】", // 卡标题，建议带【】
        "level": 4, // 1～4 → L1 提示 / L2 关注 / L3 高 / L4 重大
        "levelLabel": "L4（重大）", // 徽章展示全文，原样渲染
        "confidence": "中", // 高 / 中 / 低 → 展示「置信度 中」
        "risk": "有效线索 **2356** 个，金额 **500.0** 亿元", // 「风险」正文；数字 **加粗**
        "rootCause": "线索金额仅为年度销售目标的 **1.57** 倍，低于建议覆盖倍数，市场线索蓄水不足" // 「根因分析」
      },
      {
        "id": "customer", // 稳定 key
        "title": "【客户】", // 卡标题
        "level": 4, // L4 重大
        "levelLabel": "L4（重大）", // 徽章展示全文，原样渲染
        "confidence": "中", // 置信度
        "risk": "战略客户覆盖率 **62%**，无商机战略客户 **7** 家", // 「风险」正文
        "rootCause": "头部客户突破慢，关键客户分级字段缺失，跟进节奏不齐" // 「根因分析」
      },
      {
        "id": "opportunity", // 稳定 key
        "title": "【商机】", // 卡标题
        "level": 4, // L4 重大
        "levelLabel": "L4（重大）", // 徽章展示全文，原样渲染
        "confidence": "中", // 置信度
        "risk": "商机预测 **79.9** GWh，仅覆盖年度目标 **87.8%**（建议值：120%）", // 「风险」正文
        "rootCause": "方案推动与报价阶段积压明显，转化周期拉长导致预测缺口扩大" // 「根因分析」
      },
      {
        "id": "launch", // 稳定 key
        "title": "【推新】", // 卡标题
        "level": 3, // L3 高
        "levelLabel": "L3（高）", // 徽章展示全文，原样渲染
        "confidence": "中", // 置信度
        "risk": "新品商机占比 **18%**，推新目标达成率 **64%**", // 「风险」正文
        "rootCause": "新品导入节奏慢，技术交流与报价环节协同不足" // 「根因分析」
      }
    ]
  }
}
```

### 4.2转化风险

注：每张卡片下面还需要产品补充原型，这里输入还不全。

位置：经营看板--基于经营偏差，重点关注 5 类风险--跳转到分析详情--转化风险--AI风险洞察卡片组

示图：![image.png](https://alidocs.oss-cn-zhangjiakou.aliyuncs.com/res/eonavxLD0jYNjqXx/img/ac429d09-edf7-4799-9ba1-3d704686b493.png)

入参（总裁视角和产品部视角只有viewpoint不一样）：

```plaintext
{
  "cardId": "conversion-insight",
  "componentType": "ai-risk-insight-cards", // 组件类型，出参为竖卡 items[]
  // "componentId": "ai-risk-insight-cards-m4pkcay0", // 组件实例 id
  // "embedPath": [], // 组件放置路径；该发布看板顶层为空数组 []
  "filters": [
    {
      "identifierCode": "YWLN_D044", // 年度维度编码
      "operator": {
        "code": "BETWEEN", // 区间
        "type": "DATE" // 日期
      },
      "value": ["2025-01-01", "2025-12-31"], // 2025 全年
      "valueType": "ABSOLUTE" // 绝对日期
    }
  ],
  "viewpoint": {
    "label": "总裁视角", // 视角展示名
    "value": "总裁视角" // 先与 label 同值
  }
}
```

出参：

```plaintext
{
  "success": true, // 是否成功
  "code": 200, // 成功码
  "message": "ok", // 提示文案
  "data": {
    "items": [ // 竖向叠卡，张数由 AI 决定
      {
        "id": "opp-acquire", // 稳定 key
        "title": "【商机获取】", // 卡标题，建议带【】
        "level": 3, // 1～4 → L1 提示 / L2 关注 / L3 高 / L4 重大
        "levelLabel": "L3（高）", // 徽章展示全文，原样渲染
        "confidence": "中", // 高 / 中 / 低 → 展示「置信度 中」
        "risk": "超期未完成 **12.0** GWh，其中 **5.0** GWh 严重超期。", // 「风险」正文；数字 **加粗**
        "rootCause": "商机获取阶段推进滞后；其中18个项目存在关键需求字段缺失或版本冲突，涉及4.2 GWh，客户需求与预算未同步确认，销售预测更新滞后。" // 「根因分析」
      },
      {
        "id": "tech-exchange", // 稳定 key
        "title": "【技术交流】", // 卡标题
        "level": 3, // L3 高
        "levelLabel": "L3（高）", // 徽章展示全文，原样渲染
        "confidence": "中", // 置信度
        "risk": "超期未完成 **10.3** GWh。", // 「风险」正文
        "rootCause": "12个准入项目超期，涉及6.1 GWh；8个立项项目超期，涉及4.2 GWh，最长超期35天。样品测试排期、资质资料补齐及技术输入影响节点推进。" // 「根因分析」
      },
      {
        "id": "quote", // 稳定 key
        "title": "【报价】", // 卡标题
        "level": 2, // L2 关注
        "levelLabel": "L2（关注）", // 徽章展示全文，原样渲染
        "confidence": "中", // 置信度
        "risk": "**5.6** GWh 的报价周期超过 **7** 天。", // 「风险」正文
        "rootCause": "成本测算和例外审批耗时较长，最长超期19天；另有9个项目在30天内改价3次及以上，涉及2.8亿元，缺少相应需求变更记录。" // 「根因分析」
      },
      {
        "id": "solution-push", // 稳定 key
        "title": "【方案推动】", // 卡标题
        "level": 3, // L3 高
        "levelLabel": "L3（高）", // 徽章展示全文，原样渲染
        "confidence": "中", // 置信度
        "risk": "超期未完成 **9.7** GWh。", // 「风险」正文
        "rootCause": "11个项目技术协议超期未签，涉及5.5 GWh；7个项目质保协议超期未签，涉及4.2 GWh。性能承诺、质保责任和信保条件未达成一致。" // 「根因分析」
      },
      {
        "id": "bid", // 稳定 key
        "title": "【投标】", // 卡标题
        "level": 3, // L3 高
        "levelLabel": "L3（高）", // 徽章展示全文，原样渲染
        "confidence": "中", // 置信度
        "risk": "按项目数计算的中标率由上期**60.0%**降至**49.0%**（**24/49**项），低于目标**80.0%**共**31.0**个百分点；丢标**4.1** GWh，弃标**1.1** GWh。", // 「风险」正文
        "rootCause": "中标率环比下降11.0个百分点，报价竞争力、技术方案适配及承诺交期是丢标、弃标的主要影响因素。" // 「根因分析」
      },
      {
        "id": "contract-sign", // 稳定 key
        "title": "【合同签订】", // 卡标题
        "level": 3, // L3 高
        "levelLabel": "L3（高）", // 徽章展示全文，原样渲染
        "confidence": "中", // 置信度
        "risk": "未签合同**2.3** GWh，重点跟踪签约周期超过上期基数的项目；已签合同满**30**天仍未形成正式订单**3**份，涉及**0.50** GWh / **1.75**亿元，平均停留**37.0**天。", // 「风险」正文
        "rootCause": "最终价格与合同条款未达成一致影响签约，订单审批异常影响已签合同转为正式订单。" // 「根因分析」
      }
    ]
  }
}
```

## 5.AI风险分析卡片组

### 5.1商机

位置：穿透式问题分析-头盔图商机节点点击

示图：

![image.png](https://alidocs.oss-cn-zhangjiakou.aliyuncs.com/res/eonavxLD0jYNjqXx/img/fd594060-6052-4818-aa42-a71250ccf69b.png)

入参-总裁视角：

```plaintext
{
  "cardId": "opportunity-analysis",
  "componentType": "ai-risk-analysis-cards", // 组件类型，决定出参 schema
  // "componentId": "ai-risk-analysis-cards-1a6ugwos",
  // "embedPath": [
  //   {
  //     "containerId": "tab-container-zm9eyxne",
  //     "kind": "tab",
  //     "tabId": "tab-1suxx5hd",
  //     "templateId": "2127598330674642949"
  //   }
  // ],
  "filters": [
    {
      "identifierCode": "YWLN_D044",
      "operator": {
        "code": "BETWEEN",
        "type": "DATE"
      },
      "value": [
        "2025-01-01",
        "2025-12-31"
      ],
      "valueType": "ABSOLUTE"
    }
  ],
  "viewpoint": {
    "label": "总裁视角",
    "value": "总裁视角"
  }
}
```

总裁视角出参示例：

```plaintext
{
  "success": true, // 是否成功
  "code": 200, // 成功码
  "message": "ok", // 提示文案
  "data": {
    "items": [ // 横向风险分析卡，张数由 AI 决定
      {
        "id": "target", // 稳定 key；选中态与模版规则按此匹配
        "title": "目标达成风险", // 卡标题
        "level": 4, // 1～4 → L1 提示 / L2 关注 / L3 高 / L4 重大
        "levelLabel": "L4（重大）", // 徽章展示全文，原样渲染
        "confidence": "中", // 高 / 中 / 低 → 展示「置信度 中」
        "metric": "销售额缺口 **127.6** 亿元，出货缺口 **36.4** GWh", // 主指标；数字 **加粗**
        "templateId": "2127294253386399745", // 下方明细模版 id
        "analysis": [
          { "label": "产品部", "detail": "AIDC 缺口最大（35.0 亿元，达成率 48.2%），国内电力达成率最低（41.6%）。" },
          { "label": "区域", "detail": "美洲缺口最大（22.2 亿元，达成率 52.8%），东北达成率最低（66.3%）。" },
          { "label": "客户", "detail": "S1 战略客户缺口最大（18.8 亿元，达成率 50.5%）。" },
          { "label": "产品型号", "detail": "MB56 缺口最大（33.0 亿元，达成率 52.9%），LF100 达成率最低（57.1%）。" }
        ]
      },
      {
        "id": "coverage", // 稳定 key
        "title": "商机覆盖风险", // 卡标题
        "level": 4, // L4 重大
        "levelLabel": "L4（重大）", // 徽章展示全文
        "confidence": "中", // 置信度
        "metric": "商机预测 **79.9** GWh，仅覆盖年度目标 **87.8%**（建议值：120%）", // 主指标
        "templateId": "2127294298512916481", // 下方明细模版 id
        "analysis": [
          { "label": "客户分级", "detail": "战略客户缺口最大，目标 15.0 GWh，总预测 5.3 GWh，差 9.7 GWh。" },
          { "label": "客户突破", "detail": "20 家战略客户中，7 家无商机，另有 13 家已有商机但尚未进入投标。" }
        ]
      },
      {
        "id": "conversion", // 稳定 key
        "title": "商机转化风险", // 卡标题
        "level": 3, // L3 高
        "levelLabel": "L3（高）", // 徽章展示全文
        "confidence": "中", // 置信度
        "metric": "商机转化订单平均周期 **97** 天", // 主指标
        "templateId": "2127294376489222145", // 下方明细模版 id
        "analysis": [
          { "label": "阶段周期", "detail": "商机获取平均 39 天，为最长阶段，其中 5.0 GWh 严重超期。" },
          { "label": "商机流失", "detail": "商机获取丢单电量最高，为 1.00 GWh，主要涉及客户取消项目或冻结预算。" },
          { "label": "未签商机", "detail": "TOP5 合计 0.90 GWh。S3 的「非构网型电力储能项目」电量最大，为 0.23 GWh，尚待签约。" }
        ]
      }
    ]
  }
}
```

出参：

```plaintext
{ "label": "产品部"{
  "success": true, // 是否成功
  "code": 200, // 成功码
  "message": "ok", // 提示文案
  "data": {
    "items": [ // 横向风险分析卡，张数由 AI 决定
      {
        "id": "target", // 稳定 key；选中态与模版规则按此匹配
        "title": "目标达成风险", // 卡标题
        "level": 4, // 1～4 → L1 提示 / L2 关注 / L3 高 / L4 重大
        "levelLabel": "L4（重大）", // 徽章展示全文，原样渲染
        "confidence": "中", // 高 / 中 / 低 → 展示「置信度 中」
        "metric": "销售额缺口 **127.6** 亿元，出货缺口 **36.4** GWh", // 主指标；数字 **加粗**
        "templateId": "2127294253386399745", // 下方明细模版 id
        "analysis": [ // 风险分析条目
          { "label": "产品部", "detail": "AIDC 缺口最大（35.0 亿元，达成率 48.2%），国内电力达成率最低（41.6%）。" },
          { "label": "区域", "detail": "美洲缺口最大（22.2 亿元，达成率 52.8%），东北达成率最低（66.3%）。" },
          { "label": "客户", "detail": "S1 战略客户缺口最大（18.8 亿元，达成率 50.5%）。" },
          { "label": "产品型号", "detail": "MB56 缺口最大（33.0 亿元，达成率 52.9%），LF100 达成率最低（57.1%）。" }
        ]
      },
      {
        "id": "coverage", // 稳定 key
        "title": "商机覆盖风险", // 卡标题
        "level": 4, // L4 重大
        "levelLabel": "L4（重大）", // 徽章展示全文
        "confidence": "中", // 置信度
        "metric": "商机预测 **79.9** GWh，仅覆盖年度目标 **87.8%**（建议值：120%）", // 主指标
        "templateId": "2127294298512916481", // 下方明细模版 id
        "analysis": [ // 风险分析条目
          { "label": "客户分级", "detail": "战略客户缺口最大，目标 15.0 GWh，总预测 5.3 GWh，差 9.7 GWh。" },
          { "label": "客户突破", "detail": "20 家战略客户中，7 家无商机，另有 13 家已有商机但尚未进入投标。" }
        ]
      },
      {
        "id": "conversion", // 稳定 key
        "title": "商机转化风险", // 卡标题
        "level": 3, // L3 高
        "levelLabel": "L3（高）", // 徽章展示全文
        "confidence": "中", // 置信度
        "metric": "商机转化订单平均周期 **97** 天", // 主指标
        "templateId": "2127294376489222145", // 下方明细模版 id
        "analysis": [ // 风险分析条目
          { "label": "阶段周期", "detail": "方案推动平均 32 天，为最长阶段，其中 5.0 GWh 严重超期。" },
          { "label": "商机流失", "detail": "技术交流丢单电量最高，主要涉及客户取消项目或冻结预算。" },
          { "label": "未签商机", "detail": "TOP5 未签单商机电量集中；头部客户项目尚待签约。" }
        ]
      }
    ]
  }
}
```

入参-产品部视角：

```plaintext
{
  "cardId": "opportunity-analysis",
  "componentType": "ai-risk-analysis-cards", // 组件类型，出参为横向风险分析卡 items[]
  // "componentId": "ai-risk-analysis-cards-kvlojaq0", // 组件实例 id
  // "embedPath": [ // 组件放置路径；主画布为空数组 []
  //   {
  //     "containerId": "tab-container-zm9eyxne", // Tab 容器 id
  //     "kind": "tab", // 嵌套类型：tab
  //     "tabId": "tab-1suxx5hd", // 当前 Tab（穿透式问题分析）
  //     "templateId": "2127642876896837635" // Tab 内挂载的模版 id（产品部视角）
  //   }
  // ],
  "filters": [
    {
      "identifierCode": "YWLN_D044", // 年度维度编码
      "operator": {
        "code": "BETWEEN", // 区间
        "type": "DATE" // 日期
      },
      "value": ["2025-01-01", "2025-12-31"], // 2025 全年
      "valueType": "ABSOLUTE" // 绝对日期
    }
  ],
  "viewpoint": {
    "label": "产品部视角", // 视角展示名
    "value": "产品部视角" // 先与 label 同值
  },
  "node": {
    "nodeId": "2109840325158682625", // 头盔节点 id
    "nodeName": "商机" // 头盔节点名
  }
}
```

出参-产品部视角（目标达成风险的templateId不一样）：

```plaintext
{
  "success": true, // 是否成功
  "code": 200, // 成功码
  "message": "ok", // 提示文案
  "data": {
    "items": [ // 横向风险分析卡，张数由 AI 决定
      {
        "id": "target", // 稳定 key；选中态与模版规则按此匹配
        "title": "目标达成风险", // 卡标题
        "level": 4, // 1～4 → L1 提示 / L2 关注 / L3 高 / L4 重大
        "levelLabel": "L4（重大）", // 徽章展示全文，原样渲染
        "confidence": "中", // 高 / 中 / 低 → 展示「置信度 中」
        "metric": "销售额缺口 **127.6** 亿元，出货缺口 **36.4** GWh", // 主指标；数字 **加粗**
        "templateId": "2128368298215309313", // 下方明细模版 id（容器 template-pdeqcfln）
        "analysis": [
          { "label": "产品部", "detail": "AIDC 缺口最大（35.0 亿元，达成率 48.2%），国内电力达成率最低（41.6%）。" },
          { "label": "区域", "detail": "美洲缺口最大（22.2 亿元，达成率 52.8%），东北达成率最低（66.3%）。" },
          { "label": "客户", "detail": "S1 战略客户缺口最大（18.8 亿元，达成率 50.5%）。" },
          { "label": "产品型号", "detail": "MB56 缺口最大（33.0 亿元，达成率 52.9%），LF100 达成率最低（57.1%）。" }
        ]
      },
      {
        "id": "coverage", // 稳定 key
        "title": "商机覆盖风险", // 卡标题
        "level": 4, // L4 重大
        "levelLabel": "L4（重大）", // 徽章展示全文
        "confidence": "中", // 置信度
        "metric": "商机预测 **79.9** GWh，仅覆盖年度目标 **87.8%**（建议值：120%）", // 主指标
        "templateId": "2127294298512916481", // 下方明细模版 id
        "analysis": [
          { "label": "客户分级", "detail": "战略客户缺口最大，目标 15.0 GWh，总预测 5.3 GWh，差 9.7 GWh。" },
          { "label": "客户突破", "detail": "20 家战略客户中，7 家无商机，另有 13 家已有商机但尚未进入投标。" }
        ]
      },
      {
        "id": "conversion", // 稳定 key
        "title": "商机转化风险", // 卡标题
        "level": 3, // L3 高
        "levelLabel": "L3（高）", // 徽章展示全文
        "confidence": "中", // 置信度
        "metric": "商机转化订单平均周期 **97** 天", // 主指标
        "templateId": "2127294376489222145", // 下方明细模版 id
        "analysis": [
          { "label": "阶段周期", "detail": "商机获取平均 39 天，为最长阶段，其中 5.0 GWh 严重超期。" },
          { "label": "商机流失", "detail": "商机获取丢单电量最高，为 1.00 GWh，主要涉及客户取消项目或冻结预算。" },
          { "label": "未签商机", "detail": "TOP5 合计 0.90 GWh。S3 的「非构网型电力储能项目」电量最大，为 0.23 GWh，尚待签约。" }
        ]
      }
    ]
  }
}
```

### 5.2订单

位置：穿透式问题分析-头盔图订单节点点击

示图：![image.png](https://alidocs.oss-cn-zhangjiakou.aliyuncs.com/res/eonavxLD0jYNjqXx/img/728c8425-bb7a-4e79-844f-d1288eefd390.png)

入参：

```plaintext
{
  "cardId": "order-analysis",
  "componentType": "ai-risk-analysis-cards", // 组件类型，出参为横向风险分析卡 items[]
  // "componentId": "ai-risk-analysis-cards-1a6ugwos", // 组件实例 id
  // "embedPath": [ // 组件放置路径；主画布为空数组 []
  //   {
  //     "containerId": "tab-container-zm9eyxne", // Tab 容器 id
  //     "kind": "tab", // 嵌套类型：tab
  //     "tabId": "tab-1suxx5hd", // 当前 Tab（穿透式问题分析）
  //     "templateId": "2127598330674642949" // Tab 内挂载的模版 id（总裁视角）
  //   }
  // ],
  "filters": [
    {
      "identifierCode": "YWLN_D044", // 年度维度编码
      "operator": {
        "code": "BETWEEN", // 区间
        "type": "DATE" // 日期
      },
      "value": ["2025-01-01", "2025-12-31"], // 2025 全年
      "valueType": "ABSOLUTE" // 绝对日期
    }
  ],
  "viewpoint": {
    "label": "总裁视角", // 视角展示名
    "value": "总裁视角" // 先与 label 同值
  },
  "node": {
    "nodeId": "2109840573998350338", // 头盔节点 id
    "nodeName": "订单" // 头盔节点名
  }
}
```

出参

```plaintext
{
  "success": true, // 是否成功
  "code": 200, // 成功码
  "message": "ok", // 提示文案
  "data": {
    "items": [ // 横向风险分析卡，张数由 AI 决定
      {
        "id": "price", // 稳定 key；选中态与模版规则按此匹配
        "title": "价格恶化风险", // 卡标题
        "level": 3, // 1～4 → L1 提示 / L2 关注 / L3 高 / L4 重大
        "levelLabel": "L3（高）", // 徽章展示全文，原样渲染
        "confidence": "中", // 高 / 中 / 低 → 展示「置信度 中」
        "metric": "平均售价呈波动下降趋势，其中红区订单产品平均售价也环比下降 **2.1%**", // 主指标；数字 **加粗**
        "templateId": "2127294570450616322", // 下方明细模版 id
        "analysis": [
          { "label": "产品售价", "detail": "1–10 月三款产品降幅居前，LF280K 降幅居产品型号首位。" },
          { "label": "红区订单", "detail": "红区均价逐月下降；S1 战略客户降幅居大客户样本首位。" },
          { "label": "大客户量价", "detail": "战略与核心客户样本销售额较 1 月增长，加权均价下降，头部客户降幅最大。" }
        ]
      },
      {
        "id": "structure", // 稳定 key
        "title": "结构变化风险", // 卡标题
        "level": 2, // L2 关注
        "levelLabel": "L2（关注）", // 徽章展示全文
        "confidence": "中", // 置信度
        "metric": "10 月发货集中于电芯，**PACK** 占比回落", // 主指标
        "templateId": "2127294461654564866", // 下方明细模版 id
        "analysis": [
          { "label": "产品结构变化", "detail": "10 月电芯仍是主要出货类型；PACK 占比相对 1 月有所回落。" },
          { "label": "客户结构变化", "detail": "战略、重要、一般客户发货占比波动；战略客户集中度偏高。" },
          { "label": "区域结构变化", "detail": "国内发货占比回落，国外占比抬升。" }
        ]
      }
    ]
  }
}
```

入参-产品部视角：

```plaintext
{
  "cardId": "order-analysis",
  "componentType": "ai-risk-analysis-cards", // 组件类型，出参为横向风险分析卡 items[]
  // "componentId": "ai-risk-analysis-cards-kvlojaq0", // 组件实例 id
  // "embedPath": [ // 组件放置路径；主画布为空数组 []
  //   {
  //     "containerId": "tab-container-zm9eyxne", // Tab 容器 id
  //     "kind": "tab", // 嵌套类型：tab
  //     "tabId": "tab-1suxx5hd", // 当前 Tab（穿透式问题分析）
  //     "templateId": "2127642876896837635" // Tab 内挂载的模版 id（产品部视角）
  //   }
  // ],
  "filters": [
    {
      "identifierCode": "YWLN_D044", // 年度维度编码
      "operator": {
        "code": "BETWEEN", // 区间
        "type": "DATE" // 日期
      },
      "value": ["2025-01-01", "2025-12-31"], // 2025 全年
      "valueType": "ABSOLUTE" // 绝对日期
    }
  ],
  "viewpoint": {
    "label": "产品部视角", // 视角展示名
    "value": "产品部视角" // 先与 label 同值
  },
  "node": {
    "nodeId": "2109840573998350338", // 头盔节点 id
    "nodeName": "订单" // 头盔节点名
  }
}
```

出参-产品部视角（结构变化风险templateId不一样）：

```plaintext
{
  "success": true, // 是否成功
  "code": 200, // 成功码
  "message": "ok", // 提示文案
  "data": {
    "items": [ // 横向风险分析卡，张数由 AI 决定
      {
        "id": "price", // 稳定 key；选中态与模版规则按此匹配
        "title": "价格恶化风险", // 卡标题
        "level": 3, // 1～4 → L1 提示 / L2 关注 / L3 高 / L4 重大
        "levelLabel": "L3（高）", // 徽章展示全文，原样渲染
        "confidence": "中", // 高 / 中 / 低 → 展示「置信度 中」
        "metric": "平均售价呈波动下降趋势，其中红区订单产品平均售价也环比下降 **2.1%**", // 主指标；数字 **加粗**
        "templateId": "2127294570450616322", // 下方明细模版 id
        "analysis": [
          { "label": "产品售价", "detail": "1–10 月三款产品降幅居前，LF280K 降幅居产品型号首位。" },
          { "label": "红区订单", "detail": "红区均价逐月下降；S1 战略客户降幅居大客户样本首位。" },
          { "label": "大客户量价", "detail": "战略与核心客户样本销售额较 1 月增长，加权均价下降，头部客户降幅最大。" }
        ]
      },
      {
        "id": "structure", // 稳定 key
        "title": "结构变化风险", // 卡标题
        "level": 2, // L2 关注
        "levelLabel": "L2（关注）", // 徽章展示全文
        "confidence": "中", // 置信度
        "metric": "10 月发货集中于电芯，**PACK** 占比回落", // 主指标
        "templateId": "2130129048030732290", // 下方明细模版 id
        "analysis": [
          { "label": "产品结构变化", "detail": "10 月电芯仍是主要出货类型；PACK 占比相对 1 月有所回落。" },
          { "label": "客户结构变化", "detail": "战略、重要、一般客户发货占比波动；战略客户集中度偏高。" },
          { "label": "区域结构变化", "detail": "国内发货占比回落，国外占比抬升。" }
        ]
      }
    ]
  }
}
```

### 5.3交付

位置：穿透式问题分析-头盔图订单节点点击

示图：

![image.png](https://alidocs.oss-cn-zhangjiakou.aliyuncs.com/res/eonavxLD0jYNjqXx/img/73b52e09-9099-4751-88ae-1d3a78aceea8.png)

入参：

```plaintext
{
  "cardId": "delivery-analysis",
  "componentType": "ai-risk-analysis-cards", // 组件类型，出参为横向风险分析卡 items[]
  // "componentId": "ai-risk-analysis-cards-1a6ugwos", // 组件实例 id
  // "embedPath": [ // 组件放置路径；主画布为空数组 []
  //   {
  //     "containerId": "tab-container-zm9eyxne", // Tab 容器 id
  //     "kind": "tab", // 嵌套类型：tab
  //     "tabId": "tab-1suxx5hd", // 当前 Tab（穿透式问题分析）
  //     "templateId": "2127598330674642949" // Tab 内挂载的模版 id（总裁视角）
  //   }
  // ],
  "filters": [
    {
      "identifierCode": "YWLN_D044", // 年度维度编码
      "operator": {
        "code": "BETWEEN", // 区间
        "type": "DATE" // 日期
      },
      "value": ["2025-01-01", "2025-12-31"], // 2025 全年
      "valueType": "ABSOLUTE" // 绝对日期
    }
  ],
  "viewpoint": {
    "label": "总裁视角", // 视角展示名
    "value": "总裁视角" // 先与 label 同值
  },
  "node": {
    "nodeId": "2109840696539136002", // 头盔节点 id
    "nodeName": "交付" // 头盔节点名
  }
}
```

出参:

```plaintext
{
  "success": true, // 是否成功
  "code": 200, // 成功码
  "message": "ok", // 提示文案
  "data": {
    "items": [ // 横向风险分析卡，张数由 AI 决定
      {
        "id": "coordination", // 稳定 key；选中态与模版规则按此匹配
        "title": "产销协同风险", // 卡标题
        "level": 3, // 1～4 → L1 提示 / L2 关注 / L3 高 / L4 重大
        "levelLabel": "L3（高）", // 徽章展示全文，原样渲染
        "confidence": "中", // 高 / 中 / 低 → 展示「置信度 中」
        "metric": "1–10 月实际订单电量比销售预测少 **12.4** GWh", // 主指标；数字 **加粗**
        "templateId": "2127294667360010241", // 下方明细模版 id
        "analysis": [
          { "label": "订单变动", "detail": "S8 战略客户取消电量最高；S10 战略客户变更电量最高。" },
          { "label": "计划偏差", "detail": "S1 战略客户缺口最大，少 1.2 GWh。" },
          { "label": "产能偏差", "detail": "国际电力产品部缺口最大，少 1.5 GWh，销售额达成率 53.4%。" },
          { "label": "生产偏差", "detail": "MB56、LF668 计划外少发，MB31 计划外多发。" }
        ]
      },
      {
        "id": "recognition", // 稳定 key
        "title": "收入确认风险", // 卡标题
        "level": 3, // L3 高
        "levelLabel": "L3（高）", // 徽章展示全文
        "confidence": "中", // 置信度
        "metric": "**15.7** 亿元待确认（模拟）", // 主指标
        "templateId": "2127294779075297281", // 下方明细模版 id
        "analysis": [
          { "label": "待确认状态", "detail": "已生产未发货金额最高（8.4 亿元）；已发货未验收、已签合同未成单、已验收未达确认条件分别为 3.1、2.6、1.6 亿元。" },
          { "label": "待建单合同", "detail": "涉及待建单合同电量与停留天数偏高；头部客户滞留最久。" }
        ]
      }
    ]
  }
}
```

入参-产品部视角：

```plaintext
{
  "cardId": "delivery-analysis",
  "componentType": "ai-risk-analysis-cards", // 组件类型，出参为横向风险分析卡 items[]
  // "componentId": "ai-risk-analysis-cards-kvlojaq0", // 组件实例 id
  // "embedPath": [ // 组件放置路径；主画布为空数组 []
  //   {
  //     "containerId": "tab-container-zm9eyxne", // Tab 容器 id
  //     "kind": "tab", // 嵌套类型：tab
  //     "tabId": "tab-1suxx5hd", // 当前 Tab（穿透式问题分析）
  //     "templateId": "2127642876896837635" // Tab 内挂载的模版 id（产品部视角）
  //   }
  // ],
  "filters": [
    {
      "identifierCode": "YWLN_D044", // 年度维度编码
      "operator": {
        "code": "BETWEEN", // 区间
        "type": "DATE" // 日期
      },
      "value": ["2025-01-01", "2025-12-31"], // 2025 全年
      "valueType": "ABSOLUTE" // 绝对日期
    }
  ],
  "viewpoint": {
    "label": "产品部视角", // 视角展示名
    "value": "产品部视角" // 先与 label 同值
  },
  "node": {
    "nodeId": "2109840696539136002", // 头盔节点 id
    "nodeName": "交付" // 头盔节点名
  }
}
```