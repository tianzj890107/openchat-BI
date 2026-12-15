# AI组件出入参定义

总裁视角：[http://pdt-dev.eimos.com/dashboard/release/2127598330674642946?pure=true](http://pdt-dev.eimos.com/dashboard/release/2127598330674642946?pure=true)

产品部视角：[http://pdt-dev.eimos.com/dashboard/release/2127642876896837633?pure=true](http://pdt-dev.eimos.com/dashboard/release/2127642876896837633?pure=true)

PDT 前端调用 `POST /api/ontology-agentic-analytics/api/cockpit/ai-components/query`，请求体为 `application/json`。

PDT 完整地址为 `http://pdt-dev.eimos.com/api/ontology-agentic-analytics/api/cockpit/ai-components/query`。

`cardId` 是必填的业务卡片 ID。总裁和产品部的同一业务卡使用同一个 `cardId`，筛选范围和视角由 `filters` 和 `viewpoint` 指定。`componentType` 和 `node` 可用于前端展示。

战略客户、重点客户、无商机和 TOP5 订单明细随对应总结卡返回，表在 `data.datasets.table`。第 3.1、3.2 节的商机转化风险明细表和商机流失风险明细表各自传自己的 `cardId`。

## 1.AI风险卡片组- 5 类风险卡片√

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

入参-产品部视角（componentId、embedPath、viewpoint不一样值）：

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

### 2.1增长风险√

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
  "success": true, // 调用是否成功
  "code": 200, // 业务码，200 表示成功
  "message": "ok", // 提示文案
  "data": {
    "title": "AI 分析 · 平均转化周期", // 橙星旁标题；不传则前端显示「AI 分析」
    "content": "【商机获取】超期未完成 **2.95** GWh，其中 **1.23** GWh 严重超期。【技术交流】超期未完成 **2.53** GWh。【报价】**1.38** GWh 的报价周期超过 7 天。【方案推动】超期未完成 **2.38** GWh。【投标】按项目数计算的中标率由上期 **60.0%** 降至 **49.0%**（24/49 项），低于目标 **80.0%** 共 **31.0** 个百分点。", // Markdown
    "datasets": {}
  }
}
```

### 2.2转化风险√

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
  "success": true, // 调用是否成功
  "code": 200, // 业务码，200 表示成功
  "message": "ok", // 提示文案
  "data": {
    "title": "AI 分析 · 平均转化周期", // 橙星旁标题；不传则前端显示「AI 分析」
    "content": "【商机获取】超期未完成 **2.95** GWh，其中 **1.23** GWh 严重超期。【技术交流】超期未完成 **2.53** GWh。【报价】**1.38** GWh 的报价周期超过 7 天。【方案推动】超期未完成 **2.38** GWh。【投标】按项目数计算的中标率由上期 **60.0%** 降至 **49.0%**（24/49 项），低于目标 **80.0%** 共 **31.0** 个百分点。", // Markdown
    "datasets": {}
  }
}
```

### 2.3销售额/出货量问题概况√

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

入参-产品部视角（componentId、embedPath、viewpoint不一样值）：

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

### 2.4战略客户（出参改）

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
      "title": "AI 总结",
      "content": "当前筛选共 **20** 家客户，目标 **15,000 MWh**，商机预测 **8,270 MWh**，覆盖率 **55.1%**。预测缺口 **6,730 MWh**。\n**7** 家本年无预测。缺口优先关注 S8（800 MWh）、S20（700 MWh）、S15（600 MWh）。未签单商机预测合计 **5,300 MWh**，可逐项跟进合同签署进度。",
      "datasets": {
        "table": {
          "slots": {
            "tableFields": [
              {
                "identifierCode": "客户",
                "label": "客户",
                "fieldType": "Dimension"
              },
              {
                "identifierCode": "客户分级",
                "label": "客户分级",
                "fieldType": "Dimension"
              },
              {
                "identifierCode": "规划目标(MWh)",
                "label": "规划目标(MWh)",
                "fieldType": "Indicator"
              },
              {
                "identifierCode": "已签单商机预测(MWh)",
                "label": "已签单商机预测(MWh)",
                "fieldType": "Indicator"
              },
              {
                "identifierCode": "未签单商机预测(MWh)",
                "label": "未签单商机预测(MWh)",
                "fieldType": "Indicator"
              },
              {
                "identifierCode": "商机预测合计(MWh)",
                "label": "商机预测合计(MWh)",
                "fieldType": "Indicator"
              },
              {
                "identifierCode": "目标差距(MWh)",
                "label": "目标差距(MWh)",
                "fieldType": "Indicator"
              },
              {
                "identifierCode": "覆盖率",
                "label": "覆盖率",
                "fieldType": "Indicator"
              },
              {
                "identifierCode": "已下单(MWh)",
                "label": "已下单(MWh)",
                "fieldType": "Indicator"
              },
              {
                "identifierCode": "订单缺口(MWh)",
                "label": "订单缺口(MWh)",
                "fieldType": "Indicator"
              },
              {
                "identifierCode": "销售代表",
                "label": "销售代表",
                "fieldType": "Dimension"
              },
              {
                "identifierCode": "风险提示",
                "label": "风险提示",
                "fieldType": "Dimension"
              }
            ]
          },
          "children": {
            "slots": {
              "tableFields": [
                {
                  "identifierCode": "商机 ID",
                  "label": "商机 ID",
                  "fieldType": "Dimension"
                },
                {
                  "identifierCode": "客户",
                  "label": "客户",
                  "fieldType": "Dimension"
                },
                {
                  "identifierCode": "项目名称",
                  "label": "项目名称",
                  "fieldType": "Dimension"
                },
                {
                  "identifierCode": "所属销售中心",
                  "label": "所属销售中心",
                  "fieldType": "Dimension"
                },
                {
                  "identifierCode": "产品类型",
                  "label": "产品类型",
                  "fieldType": "Dimension"
                },
                {
                  "identifierCode": "电芯型号",
                  "label": "电芯型号",
                  "fieldType": "Dimension"
                },
                {
                  "identifierCode": "本年预测电量（MWh）",
                  "label": "本年预测电量（MWh）",
                  "fieldType": "Indicator"
                },
                {
                  "identifierCode": "本年预测金额（万元）",
                  "label": "本年预测金额（万元）",
                  "fieldType": "Indicator"
                },
                {
                  "identifierCode": "所处阶段",
                  "label": "所处阶段",
                  "fieldType": "Dimension"
                },
                {
                  "identifierCode": "销售代表",
                  "label": "销售代表",
                  "fieldType": "Dimension"
                }
              ]
            }
          },
          "rows": [
            {
              "客户": "S8",
              "客户分级": "战略客户",
              "规划目标(MWh)": {
                "formatValue": "800",
                "unit": "MWh",
                "value": 800
              },
              "已签单商机预测(MWh)": {
                "formatValue": "0",
                "unit": "MWh",
                "value": 0
              },
              "未签单商机预测(MWh)": {
                "formatValue": "0",
                "unit": "MWh",
                "value": 0
              },
              "商机预测合计(MWh)": {
                "formatValue": "0",
                "unit": "MWh",
                "value": 0
              },
              "目标差距(MWh)": {
                "formatValue": "800",
                "unit": "MWh",
                "value": 800
              },
              "覆盖率": {
                "formatValue": "0.0",
                "unit": "%",
                "value": 0
              },
              "已下单(MWh)": {
                "formatValue": "0",
                "unit": "MWh",
                "value": 0
              },
              "订单缺口(MWh)": {
                "formatValue": "0",
                "unit": "MWh",
                "value": 0
              },
              "销售代表": "郑凯",
              "风险提示": "本年无预测",
              "商机列表": [
                {
                  "商机 ID": "SJ-S8-U01",
                  "客户": "S8",
                  "项目名称": "整站储能PACK项目",
                  "所属销售中心": "AIDC产品部",
                  "产品类型": "PACK",
                  "电芯型号": "MB31",
                  "本年预测电量（MWh）": {
                    "formatValue": "0",
                    "unit": "MWh",
                    "value": 0
                  },
                  "本年预测金额（万元）": "—",
                  "所处阶段": "P0 商机获取",
                  "销售代表": "郑凯"
                },
                {
                  "商机 ID": "SJ-S8-U02",
                  "客户": "S8",
                  "项目名称": "电力储能电芯项目",
                  "所属销售中心": "国内电力产品部",
                  "产品类型": "电芯",
                  "电芯型号": "LF280K",
                  "本年预测电量（MWh）": {
                    "formatValue": "0",
                    "unit": "MWh",
                    "value": 0
                  },
                  "本年预测金额（万元）": "—",
                  "所处阶段": "P1 技术交流",
                  "销售代表": "郑凯"
                },
                {
                  "商机 ID": "SJ-S8-U03",
                  "客户": "S8",
                  "项目名称": "工商业储能配套项目",
                  "所属销售中心": "构网型产品部",
                  "产品类型": "PACK",
                  "电芯型号": "MB56",
                  "本年预测电量（MWh）": {
                    "formatValue": "0",
                    "unit": "MWh",
                    "value": 0
                  },
                  "本年预测金额（万元）": "—",
                  "所处阶段": "P2 方案推动",
                  "销售代表": "郑凯"
                },
                {
                  "商机 ID": "SJ-S8-S01",
                  "客户": "S8",
                  "项目名称": "整站储能PACK项目",
                  "所属销售中心": "AIDC产品部",
                  "产品类型": "PACK",
                  "电芯型号": "MB31",
                  "本年预测电量（MWh）": {
                    "formatValue": "0",
                    "unit": "MWh",
                    "value": 0
                  },
                  "本年预测金额（万元）": "—",
                  "所处阶段": "P4 批量交付",
                  "销售代表": "郑凯"
                },
                {
                  "商机 ID": "SJ-S8-S02",
                  "客户": "S8",
                  "项目名称": "电力储能电芯项目",
                  "所属销售中心": "国内电力产品部",
                  "产品类型": "电芯",
                  "电芯型号": "LF280K",
                  "本年预测电量（MWh）": {
                    "formatValue": "0",
                    "unit": "MWh",
                    "value": 0
                  },
                  "本年预测金额（万元）": "—",
                  "所处阶段": "P4 批量交付",
                  "销售代表": "郑凯"
                },
                {
                  "商机 ID": "SJ-S8-S03",
                  "客户": "S8",
                  "项目名称": "工商业储能配套项目",
                  "所属销售中心": "构网型产品部",
                  "产品类型": "PACK",
                  "电芯型号": "MB56",
                  "本年预测电量（MWh）": {
                    "formatValue": "0",
                    "unit": "MWh",
                    "value": 0
                  },
                  "本年预测金额（万元）": "—",
                  "所处阶段": "P4 批量交付",
                  "销售代表": "郑凯"
                }
              ]
            }
          ]
        }
      }
    }
}
```

入参-产品部视角（embedPath、viewpoint不一样）：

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

### 2.5重点客户（出参改）

改动要点：规划目标/已签未签/合计/差距/已下单/订单缺口单位 → MWh；覆盖率去掉「已签／未签／总」；风险提示与正文「尚无商机」→「本年无预测」；子表电量/预测金额 → 本年预测电量（MWh）/本年预测金额（万元）。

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
      "title": "AI 总结",
      "content": "当前筛选共 **10** 家客户，目标 **3,500 MWh**，商机预测 **1,490 MWh**，覆盖率 **42.6%**。预测缺口 **2,010 MWh**。\n**3** 家本年无预测。缺口优先关注 K8（300 MWh）、K5（240 MWh）、K2（200 MWh）。未签单商机预测合计 **890 MWh**，可逐项跟进合同签署进度。",
      "datasets": {
        "table": {
          "slots": {
            "tableFields": [
              {
                "identifierCode": "客户",
                "label": "客户",
                "fieldType": "Dimension"
              },
              {
                "identifierCode": "客户分级",
                "label": "客户分级",
                "fieldType": "Dimension"
              },
              {
                "identifierCode": "规划目标(MWh)",
                "label": "规划目标(MWh)",
                "fieldType": "Indicator"
              },
              {
                "identifierCode": "已签单商机预测(MWh)",
                "label": "已签单商机预测(MWh)",
                "fieldType": "Indicator"
              },
              {
                "identifierCode": "未签单商机预测(MWh)",
                "label": "未签单商机预测(MWh)",
                "fieldType": "Indicator"
              },
              {
                "identifierCode": "商机预测合计(MWh)",
                "label": "商机预测合计(MWh)",
                "fieldType": "Indicator"
              },
              {
                "identifierCode": "目标差距(MWh)",
                "label": "目标差距(MWh)",
                "fieldType": "Indicator"
              },
              {
                "identifierCode": "覆盖率",
                "label": "覆盖率",
                "fieldType": "Indicator"
              },
              {
                "identifierCode": "已下单(MWh)",
                "label": "已下单(MWh)",
                "fieldType": "Indicator"
              },
              {
                "identifierCode": "订单缺口(MWh)",
                "label": "订单缺口(MWh)",
                "fieldType": "Indicator"
              },
              {
                "identifierCode": "销售代表",
                "label": "销售代表",
                "fieldType": "Dimension"
              },
              {
                "identifierCode": "风险提示",
                "label": "风险提示",
                "fieldType": "Dimension"
              }
            ]
          },
          "children": {
            "slots": {
              "tableFields": [
                {
                  "identifierCode": "商机 ID",
                  "label": "商机 ID",
                  "fieldType": "Dimension"
                },
                {
                  "identifierCode": "客户",
                  "label": "客户",
                  "fieldType": "Dimension"
                },
                {
                  "identifierCode": "项目名称",
                  "label": "项目名称",
                  "fieldType": "Dimension"
                },
                {
                  "identifierCode": "所属销售中心",
                  "label": "所属销售中心",
                  "fieldType": "Dimension"
                },
                {
                  "identifierCode": "产品类型",
                  "label": "产品类型",
                  "fieldType": "Dimension"
                },
                {
                  "identifierCode": "电芯型号",
                  "label": "电芯型号",
                  "fieldType": "Dimension"
                },
                {
                  "identifierCode": "本年预测电量（MWh）",
                  "label": "本年预测电量（MWh）",
                  "fieldType": "Indicator"
                },
                {
                  "identifierCode": "本年预测金额（万元）",
                  "label": "本年预测金额（万元）",
                  "fieldType": "Indicator"
                },
                {
                  "identifierCode": "所处阶段",
                  "label": "所处阶段",
                  "fieldType": "Dimension"
                },
                {
                  "identifierCode": "销售代表",
                  "label": "销售代表",
                  "fieldType": "Dimension"
                }
              ]
            }
          },
          "rows": [
            {
              "客户": "K8",
              "客户分级": "重点客户",
              "规划目标(MWh)": {
                "formatValue": "300",
                "unit": "MWh",
                "value": 300
              },
              "已签单商机预测(MWh)": {
                "formatValue": "0",
                "unit": "MWh",
                "value": 0
              },
              "未签单商机预测(MWh)": {
                "formatValue": "0",
                "unit": "MWh",
                "value": 0
              },
              "商机预测合计(MWh)": {
                "formatValue": "0",
                "unit": "MWh",
                "value": 0
              },
              "目标差距(MWh)": {
                "formatValue": "300",
                "unit": "MWh",
                "value": 300
              },
              "覆盖率": {
                "formatValue": "0.0",
                "unit": "%",
                "value": 0
              },
              "已下单(MWh)": {
                "formatValue": "0",
                "unit": "MWh",
                "value": 0
              },
              "订单缺口(MWh)": {
                "formatValue": "0",
                "unit": "MWh",
                "value": 0
              },
              "销售代表": "陈静",
              "风险提示": "本年无预测",
              "商机列表": [
                {
                  "商机 ID": "SJ-K8-U01",
                  "客户": "K8",
                  "项目名称": "整站储能PACK项目",
                  "所属销售中心": "AIDC产品部",
                  "产品类型": "PACK",
                  "电芯型号": "MB31",
                  "本年预测电量（MWh）": {
                    "formatValue": "0",
                    "unit": "MWh",
                    "value": 0
                  },
                  "本年预测金额（万元）": "—",
                  "所处阶段": "P0 商机获取",
                  "销售代表": "陈静"
                },
                {
                  "商机 ID": "SJ-K8-U02",
                  "客户": "K8",
                  "项目名称": "电力储能电芯项目",
                  "所属销售中心": "国内电力产品部",
                  "产品类型": "电芯",
                  "电芯型号": "LF280K",
                  "本年预测电量（MWh）": {
                    "formatValue": "0",
                    "unit": "MWh",
                    "value": 0
                  },
                  "本年预测金额（万元）": "—",
                  "所处阶段": "P1 技术交流",
                  "销售代表": "陈静"
                },
                {
                  "商机 ID": "SJ-K8-U03",
                  "客户": "K8",
                  "项目名称": "工商业储能配套项目",
                  "所属销售中心": "构网型产品部",
                  "产品类型": "PACK",
                  "电芯型号": "MB56",
                  "本年预测电量（MWh）": {
                    "formatValue": "0",
                    "unit": "MWh",
                    "value": 0
                  },
                  "本年预测金额（万元）": "—",
                  "所处阶段": "P2 方案推动",
                  "销售代表": "陈静"
                },
                {
                  "商机 ID": "SJ-K8-S01",
                  "客户": "K8",
                  "项目名称": "整站储能PACK项目",
                  "所属销售中心": "AIDC产品部",
                  "产品类型": "PACK",
                  "电芯型号": "MB31",
                  "本年预测电量（MWh）": {
                    "formatValue": "0",
                    "unit": "MWh",
                    "value": 0
                  },
                  "本年预测金额（万元）": "—",
                  "所处阶段": "P4 批量交付",
                  "销售代表": "陈静"
                },
                {
                  "商机 ID": "SJ-K8-S02",
                  "客户": "K8",
                  "项目名称": "电力储能电芯项目",
                  "所属销售中心": "国内电力产品部",
                  "产品类型": "电芯",
                  "电芯型号": "LF280K",
                  "本年预测电量（MWh）": {
                    "formatValue": "0",
                    "unit": "MWh",
                    "value": 0
                  },
                  "本年预测金额（万元）": "—",
                  "所处阶段": "P4 批量交付",
                  "销售代表": "陈静"
                },
                {
                  "商机 ID": "SJ-K8-S03",
                  "客户": "K8",
                  "项目名称": "工商业储能配套项目",
                  "所属销售中心": "构网型产品部",
                  "产品类型": "PACK",
                  "电芯型号": "MB56",
                  "本年预测电量（MWh）": {
                    "formatValue": "0",
                    "unit": "MWh",
                    "value": 0
                  },
                  "本年预测金额（万元）": "—",
                  "所处阶段": "P4 批量交付",
                  "销售代表": "陈静"
                }
              ]
            }
          ]
        }
      }
    }
}
```

入参-产品部视角（viewpoint不一样）：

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

### 2.6本年无预测（出参改；标题无商机→本年无预测）

位置：穿透式分析-商机节点-商机覆盖风险-本年无预测

示图：

![image.png](https://alidocs.oss-cn-zhangjiakou.aliyuncs.com/res/eonavxLD0jYNjqXx/img/e271a18d-5cfb-4eef-bf74-a3fa1ad4f47b.png)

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
      "title": "AI 总结",
      "content": "当前筛选共 **10** 家客户，目标 **5,000 MWh**，商机预测 **0 MWh**，覆盖率 **0.0%**。预测缺口 **5,000 MWh**。\n**10** 家本年无预测。缺口优先关注 S8（800 MWh）、S20（700 MWh）、S15（600 MWh）。",
      "datasets": {
        "table": {
          "slots": {
            "tableFields": [
              {
                "identifierCode": "客户",
                "label": "客户",
                "fieldType": "Dimension"
              },
              {
                "identifierCode": "客户分级",
                "label": "客户分级",
                "fieldType": "Dimension"
              },
              {
                "identifierCode": "规划目标(MWh)",
                "label": "规划目标(MWh)",
                "fieldType": "Indicator"
              },
              {
                "identifierCode": "已签单商机预测(MWh)",
                "label": "已签单商机预测(MWh)",
                "fieldType": "Indicator"
              },
              {
                "identifierCode": "未签单商机预测(MWh)",
                "label": "未签单商机预测(MWh)",
                "fieldType": "Indicator"
              },
              {
                "identifierCode": "商机预测合计(MWh)",
                "label": "商机预测合计(MWh)",
                "fieldType": "Indicator"
              },
              {
                "identifierCode": "目标差距(MWh)",
                "label": "目标差距(MWh)",
                "fieldType": "Indicator"
              },
              {
                "identifierCode": "覆盖率",
                "label": "覆盖率",
                "fieldType": "Indicator"
              },
              {
                "identifierCode": "已下单(MWh)",
                "label": "已下单(MWh)",
                "fieldType": "Indicator"
              },
              {
                "identifierCode": "订单缺口(MWh)",
                "label": "订单缺口(MWh)",
                "fieldType": "Indicator"
              },
              {
                "identifierCode": "销售代表",
                "label": "销售代表",
                "fieldType": "Dimension"
              },
              {
                "identifierCode": "风险提示",
                "label": "风险提示",
                "fieldType": "Dimension"
              }
            ]
          },
          "children": {
            "slots": {
              "tableFields": [
                {
                  "identifierCode": "商机 ID",
                  "label": "商机 ID",
                  "fieldType": "Dimension"
                },
                {
                  "identifierCode": "客户",
                  "label": "客户",
                  "fieldType": "Dimension"
                },
                {
                  "identifierCode": "项目名称",
                  "label": "项目名称",
                  "fieldType": "Dimension"
                },
                {
                  "identifierCode": "所属销售中心",
                  "label": "所属销售中心",
                  "fieldType": "Dimension"
                },
                {
                  "identifierCode": "产品类型",
                  "label": "产品类型",
                  "fieldType": "Dimension"
                },
                {
                  "identifierCode": "电芯型号",
                  "label": "电芯型号",
                  "fieldType": "Dimension"
                },
                {
                  "identifierCode": "本年预测电量（MWh）",
                  "label": "本年预测电量（MWh）",
                  "fieldType": "Indicator"
                },
                {
                  "identifierCode": "本年预测金额（万元）",
                  "label": "本年预测金额（万元）",
                  "fieldType": "Indicator"
                },
                {
                  "identifierCode": "所处阶段",
                  "label": "所处阶段",
                  "fieldType": "Dimension"
                },
                {
                  "identifierCode": "销售代表",
                  "label": "销售代表",
                  "fieldType": "Dimension"
                }
              ]
            }
          },
          "rows": [
            {
              "客户": "S8",
              "客户分级": "战略客户",
              "规划目标(MWh)": {
                "formatValue": "800",
                "unit": "MWh",
                "value": 800
              },
              "已签单商机预测(MWh)": {
                "formatValue": "0",
                "unit": "MWh",
                "value": 0
              },
              "未签单商机预测(MWh)": {
                "formatValue": "0",
                "unit": "MWh",
                "value": 0
              },
              "商机预测合计(MWh)": {
                "formatValue": "0",
                "unit": "MWh",
                "value": 0
              },
              "目标差距(MWh)": {
                "formatValue": "800",
                "unit": "MWh",
                "value": 800
              },
              "覆盖率": {
                "formatValue": "0.0",
                "unit": "%",
                "value": 0
              },
              "已下单(MWh)": {
                "formatValue": "0",
                "unit": "MWh",
                "value": 0
              },
              "订单缺口(MWh)": {
                "formatValue": "0",
                "unit": "MWh",
                "value": 0
              },
              "销售代表": "郑凯",
              "风险提示": "本年无预测",
              "商机列表": [
                {
                  "商机 ID": "SJ-S8-U01",
                  "客户": "S8",
                  "项目名称": "整站储能PACK项目",
                  "所属销售中心": "AIDC产品部",
                  "产品类型": "PACK",
                  "电芯型号": "MB31",
                  "本年预测电量（MWh）": {
                    "formatValue": "0",
                    "unit": "MWh",
                    "value": 0
                  },
                  "本年预测金额（万元）": "—",
                  "所处阶段": "P0 商机获取",
                  "销售代表": "郑凯"
                },
                {
                  "商机 ID": "SJ-S8-U02",
                  "客户": "S8",
                  "项目名称": "电力储能电芯项目",
                  "所属销售中心": "国内电力产品部",
                  "产品类型": "电芯",
                  "电芯型号": "LF280K",
                  "本年预测电量（MWh）": {
                    "formatValue": "0",
                    "unit": "MWh",
                    "value": 0
                  },
                  "本年预测金额（万元）": "—",
                  "所处阶段": "P1 技术交流",
                  "销售代表": "郑凯"
                },
                {
                  "商机 ID": "SJ-S8-U03",
                  "客户": "S8",
                  "项目名称": "工商业储能配套项目",
                  "所属销售中心": "构网型产品部",
                  "产品类型": "PACK",
                  "电芯型号": "MB56",
                  "本年预测电量（MWh）": {
                    "formatValue": "0",
                    "unit": "MWh",
                    "value": 0
                  },
                  "本年预测金额（万元）": "—",
                  "所处阶段": "P2 方案推动",
                  "销售代表": "郑凯"
                },
                {
                  "商机 ID": "SJ-S8-S01",
                  "客户": "S8",
                  "项目名称": "整站储能PACK项目",
                  "所属销售中心": "AIDC产品部",
                  "产品类型": "PACK",
                  "电芯型号": "MB31",
                  "本年预测电量（MWh）": {
                    "formatValue": "0",
                    "unit": "MWh",
                    "value": 0
                  },
                  "本年预测金额（万元）": "—",
                  "所处阶段": "P4 批量交付",
                  "销售代表": "郑凯"
                },
                {
                  "商机 ID": "SJ-S8-S02",
                  "客户": "S8",
                  "项目名称": "电力储能电芯项目",
                  "所属销售中心": "国内电力产品部",
                  "产品类型": "电芯",
                  "电芯型号": "LF280K",
                  "本年预测电量（MWh）": {
                    "formatValue": "0",
                    "unit": "MWh",
                    "value": 0
                  },
                  "本年预测金额（万元）": "—",
                  "所处阶段": "P4 批量交付",
                  "销售代表": "郑凯"
                },
                {
                  "商机 ID": "SJ-S8-S03",
                  "客户": "S8",
                  "项目名称": "工商业储能配套项目",
                  "所属销售中心": "构网型产品部",
                  "产品类型": "PACK",
                  "电芯型号": "MB56",
                  "本年预测电量（MWh）": {
                    "formatValue": "0",
                    "unit": "MWh",
                    "value": 0
                  },
                  "本年预测金额（万元）": "—",
                  "所处阶段": "P4 批量交付",
                  "销售代表": "郑凯"
                }
              ]
            }
          ]
        }
      }
    }
}
```

入参-产品部视角（embedPath、viewpoint不一样）：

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

### 2.7产品平均售价月度趋势分析√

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

入参-产品部视角（embedPath、viewpoint不一样）：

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

### 2.8红区订单产品平均售价月度趋势分析√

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

入参-产品部视角（embedPath、viewpoint不一样）：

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

### 2.9大客户销售额增长与价格分析趋势图√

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

入参-产品部视角（embedPath、viewpoint不一样）：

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

### 2.10产品结构变化（出参改）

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
  "success": true, // 是否成功
  "code": 200, // 成功码
  "message": "ok", // 提示文案
  "data": {
      "title": "AI 分析",
      "content": "截至10月，电芯累计发货占比 **84%**（建议值：≤80%）。PACK 累计占比逐月下降，由 23% 降至 **14%**，出货结构进一步向电芯集中。",
      "datasets": {
        "stacked-bar": {
          "slots": {
            "categoryAxis": [
              {
                "identifierCode": "月份",
                "label": "月份",
                "fieldType": "Dimension"
              }
            ],
            "valueAxis": [
              {
                "identifierCode": "电芯",
                "label": "电芯",
                "fieldType": "Indicator",
                "stack": "stack"
              },
              {
                "identifierCode": "PACK",
                "label": "PACK",
                "fieldType": "Indicator",
                "stack": "stack"
              },
              {
                "identifierCode": "其他",
                "label": "其他",
                "fieldType": "Indicator",
                "stack": "stack"
              }
            ]
          },
          "rows": [
            {
              "月份": "截至1月",
              "电芯": {
                "value": 75,
                "unit": "%",
                "formatValue": "75"
              },
              "PACK": {
                "value": 23,
                "unit": "%",
                "formatValue": "23"
              },
              "其他": {
                "value": 2,
                "unit": "%",
                "formatValue": "2"
              }
            },
            {
              "月份": "截至2月",
              "电芯": {
                "value": 75.9,
                "unit": "%",
                "formatValue": "75.9"
              },
              "PACK": {
                "value": 22.1,
                "unit": "%",
                "formatValue": "22.1"
              },
              "其他": {
                "value": 2,
                "unit": "%",
                "formatValue": "2"
              }
            },
            {
              "月份": "截至3月",
              "电芯": {
                "value": 77.2,
                "unit": "%",
                "formatValue": "77.2"
              },
              "PACK": {
                "value": 20.8,
                "unit": "%",
                "formatValue": "20.8"
              },
              "其他": {
                "value": 2,
                "unit": "%",
                "formatValue": "2"
              }
            },
            {
              "月份": "截至4月",
              "电芯": {
                "value": 78.4,
                "unit": "%",
                "formatValue": "78.4"
              },
              "PACK": {
                "value": 19.6,
                "unit": "%",
                "formatValue": "19.6"
              },
              "其他": {
                "value": 2,
                "unit": "%",
                "formatValue": "2"
              }
            },
            {
              "月份": "截至5月",
              "电芯": {
                "value": 79.4,
                "unit": "%",
                "formatValue": "79.4"
              },
              "PACK": {
                "value": 18.6,
                "unit": "%",
                "formatValue": "18.6"
              },
              "其他": {
                "value": 2,
                "unit": "%",
                "formatValue": "2"
              }
            },
            {
              "月份": "截至6月",
              "电芯": {
                "value": 80.6,
                "unit": "%",
                "formatValue": "80.6"
              },
              "PACK": {
                "value": 17.4,
                "unit": "%",
                "formatValue": "17.4"
              },
              "其他": {
                "value": 2,
                "unit": "%",
                "formatValue": "2"
              }
            },
            {
              "月份": "截至7月",
              "电芯": {
                "value": 81.5,
                "unit": "%",
                "formatValue": "81.5"
              },
              "PACK": {
                "value": 16.5,
                "unit": "%",
                "formatValue": "16.5"
              },
              "其他": {
                "value": 2,
                "unit": "%",
                "formatValue": "2"
              }
            },
            {
              "月份": "截至8月",
              "电芯": {
                "value": 82.8,
                "unit": "%",
                "formatValue": "82.8"
              },
              "PACK": {
                "value": 15.2,
                "unit": "%",
                "formatValue": "15.2"
              },
              "其他": {
                "value": 2,
                "unit": "%",
                "formatValue": "2"
              }
            },
            {
              "月份": "截至9月",
              "电芯": {
                "value": 83.8,
                "unit": "%",
                "formatValue": "83.8"
              },
              "PACK": {
                "value": 14.2,
                "unit": "%",
                "formatValue": "14.2"
              },
              "其他": {
                "value": 2,
                "unit": "%",
                "formatValue": "2"
              }
            },
            {
              "月份": "截至10月",
              "电芯": {
                "value": 84,
                "unit": "%",
                "formatValue": "84"
              },
              "PACK": {
                "value": 14,
                "unit": "%",
                "formatValue": "14"
              },
              "其他": {
                "value": 2,
                "unit": "%",
                "formatValue": "2"
              }
            }
          ]
        }
      }
    }
}
```

入参-产品部视角（embedPath、viewpoint不一样）：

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

### 2.11客户结构变化（出参改）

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
  "success": true, // 是否成功
  "code": 200, // 成功码
  "message": "ok", // 提示文案
  "data": {
      "title": "AI 分析",
      "content": "截至10月，战略客户累计发货占比由 37% 逐月升至 **46.2%**（建议值：≤40%），客户集中度上升。",
      "datasets": {
        "stacked-bar": {
          "slots": {
            "categoryAxis": [
              {
                "identifierCode": "月份",
                "label": "月份",
                "fieldType": "Dimension"
              }
            ],
            "valueAxis": [
              {
                "identifierCode": "战略客户",
                "label": "战略客户",
                "fieldType": "Indicator",
                "stack": "stack"
              },
              {
                "identifierCode": "重点客户",
                "label": "重点客户",
                "fieldType": "Indicator",
                "stack": "stack"
              },
              {
                "identifierCode": "一般客户",
                "label": "一般客户",
                "fieldType": "Indicator",
                "stack": "stack"
              }
            ]
          },
          "rows": [
            {
              "月份": "截至1月",
              "战略客户": {
                "value": 37,
                "unit": "%",
                "formatValue": "37"
              },
              "重点客户": {
                "value": 37,
                "unit": "%",
                "formatValue": "37"
              },
              "一般客户": {
                "value": 26,
                "unit": "%",
                "formatValue": "26"
              }
            },
            {
              "月份": "截至2月",
              "战略客户": {
                "value": 37.8,
                "unit": "%",
                "formatValue": "37.8"
              },
              "重点客户": {
                "value": 36.6,
                "unit": "%",
                "formatValue": "36.6"
              },
              "一般客户": {
                "value": 25.6,
                "unit": "%",
                "formatValue": "25.6"
              }
            },
            {
              "月份": "截至3月",
              "战略客户": {
                "value": 39.2,
                "unit": "%",
                "formatValue": "39.2"
              },
              "重点客户": {
                "value": 35.9,
                "unit": "%",
                "formatValue": "35.9"
              },
              "一般客户": {
                "value": 24.9,
                "unit": "%",
                "formatValue": "24.9"
              }
            },
            {
              "月份": "截至4月",
              "战略客户": {
                "value": 40.4,
                "unit": "%",
                "formatValue": "40.4"
              },
              "重点客户": {
                "value": 35.3,
                "unit": "%",
                "formatValue": "35.3"
              },
              "一般客户": {
                "value": 24.3,
                "unit": "%",
                "formatValue": "24.3"
              }
            },
            {
              "月份": "截至5月",
              "战略客户": {
                "value": 41.4,
                "unit": "%",
                "formatValue": "41.4"
              },
              "重点客户": {
                "value": 34.8,
                "unit": "%",
                "formatValue": "34.8"
              },
              "一般客户": {
                "value": 23.8,
                "unit": "%",
                "formatValue": "23.8"
              }
            },
            {
              "月份": "截至6月",
              "战略客户": {
                "value": 42.6,
                "unit": "%",
                "formatValue": "42.6"
              },
              "重点客户": {
                "value": 34.2,
                "unit": "%",
                "formatValue": "34.2"
              },
              "一般客户": {
                "value": 23.2,
                "unit": "%",
                "formatValue": "23.2"
              }
            },
            {
              "月份": "截至7月",
              "战略客户": {
                "value": 43.6,
                "unit": "%",
                "formatValue": "43.6"
              },
              "重点客户": {
                "value": 33.7,
                "unit": "%",
                "formatValue": "33.7"
              },
              "一般客户": {
                "value": 22.7,
                "unit": "%",
                "formatValue": "22.7"
              }
            },
            {
              "月份": "截至8月",
              "战略客户": {
                "value": 44.8,
                "unit": "%",
                "formatValue": "44.8"
              },
              "重点客户": {
                "value": 33.1,
                "unit": "%",
                "formatValue": "33.1"
              },
              "一般客户": {
                "value": 22.1,
                "unit": "%",
                "formatValue": "22.1"
              }
            },
            {
              "月份": "截至9月",
              "战略客户": {
                "value": 46,
                "unit": "%",
                "formatValue": "46"
              },
              "重点客户": {
                "value": 32.5,
                "unit": "%",
                "formatValue": "32.5"
              },
              "一般客户": {
                "value": 21.5,
                "unit": "%",
                "formatValue": "21.5"
              }
            },
            {
              "月份": "截至10月",
              "战略客户": {
                "value": 46.2,
                "unit": "%",
                "formatValue": "46.2"
              },
              "重点客户": {
                "value": 32.4,
                "unit": "%",
                "formatValue": "32.4"
              },
              "一般客户": {
                "value": 21.4,
                "unit": "%",
                "formatValue": "21.4"
              }
            }
          ]
        }
      }
    }
}
```

入参-产品部视角（embedPath、viewpoint不一样）：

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

### 2.12区域结构变化（总裁）/ 销售部结构变化（产品部）（出参改）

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
  "success": true, // 是否成功
  "code": 200, // 成功码
  "message": "ok", // 提示文案
  "data": {
      "title": "AI 分析",
      "content": "截至10月，海外累计发货占比由 45% 逐月降至 **35.9%**，出货进一步向国内集中。",
      "datasets": {
        "stacked-bar": {
          "slots": {
            "categoryAxis": [
              {
                "identifierCode": "月份",
                "label": "月份",
                "fieldType": "Dimension"
              }
            ],
            "valueAxis": [
              {
                "identifierCode": "国内",
                "label": "国内",
                "fieldType": "Indicator",
                "stack": "stack"
              },
              {
                "identifierCode": "海外",
                "label": "海外",
                "fieldType": "Indicator",
                "stack": "stack"
              }
            ]
          },
          "rows": [
            {
              "月份": "截至1月",
              "国内": {
                "value": 55,
                "unit": "%",
                "formatValue": "55"
              },
              "海外": {
                "value": 45,
                "unit": "%",
                "formatValue": "45"
              }
            },
            {
              "月份": "截至2月",
              "国内": {
                "value": 55.9,
                "unit": "%",
                "formatValue": "55.9"
              },
              "海外": {
                "value": 44.1,
                "unit": "%",
                "formatValue": "44.1"
              }
            },
            {
              "月份": "截至3月",
              "国内": {
                "value": 57.2,
                "unit": "%",
                "formatValue": "57.2"
              },
              "海外": {
                "value": 42.8,
                "unit": "%",
                "formatValue": "42.8"
              }
            },
            {
              "月份": "截至4月",
              "国内": {
                "value": 58.4,
                "unit": "%",
                "formatValue": "58.4"
              },
              "海外": {
                "value": 41.6,
                "unit": "%",
                "formatValue": "41.6"
              }
            },
            {
              "月份": "截至5月",
              "国内": {
                "value": 59.4,
                "unit": "%",
                "formatValue": "59.4"
              },
              "海外": {
                "value": 40.6,
                "unit": "%",
                "formatValue": "40.6"
              }
            },
            {
              "月份": "截至6月",
              "国内": {
                "value": 60.6,
                "unit": "%",
                "formatValue": "60.6"
              },
              "海外": {
                "value": 39.4,
                "unit": "%",
                "formatValue": "39.4"
              }
            },
            {
              "月份": "截至7月",
              "国内": {
                "value": 61.5,
                "unit": "%",
                "formatValue": "61.5"
              },
              "海外": {
                "value": 38.5,
                "unit": "%",
                "formatValue": "38.5"
              }
            },
            {
              "月份": "截至8月",
              "国内": {
                "value": 62.8,
                "unit": "%",
                "formatValue": "62.8"
              },
              "海外": {
                "value": 37.2,
                "unit": "%",
                "formatValue": "37.2"
              }
            },
            {
              "月份": "截至9月",
              "国内": {
                "value": 63.9,
                "unit": "%",
                "formatValue": "63.9"
              },
              "海外": {
                "value": 36.1,
                "unit": "%",
                "formatValue": "36.1"
              }
            },
            {
              "月份": "截至10月",
              "国内": {
                "value": 64.1,
                "unit": "%",
                "formatValue": "64.1"
              },
              "海外": {
                "value": 35.9,
                "unit": "%",
                "formatValue": "35.9"
              }
            }
          ]
        }
      }
    }
}
```

入参-产品部视角（embedPath、viewpoint不一样）：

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
  "success": true, // 是否成功
  "code": 200, // 成功码
  "message": "ok", // 提示文案
  "data": {
      "title": "AI 分析",
      "content": "截至10月，海外累计发货占比由 45% 逐月降至 **35.8%**，出货进一步向国内集中。",
      "datasets": {
        "stacked-bar": {
          "slots": {
            "categoryAxis": [
              {
                "identifierCode": "月份",
                "label": "月份",
                "fieldType": "Dimension"
              }
            ],
            "valueAxis": [
              {
                "identifierCode": "运营商销售部",
                "label": "运营商销售部",
                "fieldType": "Indicator",
                "stack": "stack"
              },
              {
                "identifierCode": "集成商销售部",
                "label": "集成商销售部",
                "fieldType": "Indicator",
                "stack": "stack"
              }
            ]
          },
          "rows": [
            {
              "月份": "截至1月",
              "运营商销售部": {
                "value": 55,
                "unit": "%",
                "formatValue": "55"
              },
              "集成商销售部": {
                "value": 45,
                "unit": "%",
                "formatValue": "45"
              }
            },
            {
              "月份": "截至2月",
              "运营商销售部": {
                "value": 55.9,
                "unit": "%",
                "formatValue": "55.9"
              },
              "集成商销售部": {
                "value": 44.1,
                "unit": "%",
                "formatValue": "44.1"
              }
            },
            {
              "月份": "截至3月",
              "运营商销售部": {
                "value": 57.2,
                "unit": "%",
                "formatValue": "57.2"
              },
              "集成商销售部": {
                "value": 42.8,
                "unit": "%",
                "formatValue": "42.8"
              }
            },
            {
              "月份": "截至4月",
              "运营商销售部": {
                "value": 58.4,
                "unit": "%",
                "formatValue": "58.4"
              },
              "集成商销售部": {
                "value": 41.6,
                "unit": "%",
                "formatValue": "41.6"
              }
            },
            {
              "月份": "截至5月",
              "运营商销售部": {
                "value": 59.4,
                "unit": "%",
                "formatValue": "59.4"
              },
              "集成商销售部": {
                "value": 40.6,
                "unit": "%",
                "formatValue": "40.6"
              }
            },
            {
              "月份": "截至6月",
              "运营商销售部": {
                "value": 60.6,
                "unit": "%",
                "formatValue": "60.6"
              },
              "集成商销售部": {
                "value": 39.4,
                "unit": "%",
                "formatValue": "39.4"
              }
            },
            {
              "月份": "截至7月",
              "运营商销售部": {
                "value": 61.5,
                "unit": "%",
                "formatValue": "61.5"
              },
              "集成商销售部": {
                "value": 38.5,
                "unit": "%",
                "formatValue": "38.5"
              }
            },
            {
              "月份": "截至8月",
              "运营商销售部": {
                "value": 62.8,
                "unit": "%",
                "formatValue": "62.8"
              },
              "集成商销售部": {
                "value": 37.2,
                "unit": "%",
                "formatValue": "37.2"
              }
            },
            {
              "月份": "截至9月",
              "运营商销售部": {
                "value": 63.9,
                "unit": "%",
                "formatValue": "63.9"
              },
              "集成商销售部": {
                "value": 36.1,
                "unit": "%",
                "formatValue": "36.1"
              }
            },
            {
              "月份": "截至10月",
              "运营商销售部": {
                "value": 64.2,
                "unit": "%",
                "formatValue": "64.2"
              },
              "集成商销售部": {
                "value": 35.8,
                "unit": "%",
                "formatValue": "35.8"
              }
            }
          ]
        }
      }
    }
}
```

### 2.13订单取消与变更电量占比月度趋势（已删）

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

入参-产品部视角（embedPath、viewpoint不一样）：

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

### 2.14预测偏差分析（标题：计划偏差分析改为预测偏差分析）√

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

入参-产品部视角（embedPath、viewpoint不一样）：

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

### 2.15产能偏差分析√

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

入参-产品部视角（embedPath、viewpoint不一样）：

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

### 2.16生产偏差分析（已删）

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

入参-产品部视角（embedPath、viewpoint不一样）：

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

### 2.17 TOP5 订单明细（已删）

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

入参-产品部视角（embedPath、viewpoint不一样）：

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

### 2.18出货确认分析（新增）

位置：穿透式分析-交付节点-收入确认风险

示图：

![image.png](https://alidocs.oss-cn-zhangjiakou.aliyuncs.com/res/eonavxLD0jYNjqXx/img/449df4e6-827f-4c6b-80cc-a4ce8bc9e4ff.png)

入参示例（总裁视角和产品部视角只有viewpoint不一样）：

```plaintext
{
  "cardId": "recognition-unplanned-ship", // AI 取数卡标识（出货确认分析）
  "componentType": "ai-summary-card", // 组件类型，决定出参 schema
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
    "title": "AI 总结", // 卡片标题
    "content": "出货确认按未按计划出货的订单统计，最长滞留 **46** 天，影响金额占同期累计销售额 **191.40** 亿元的 **4.39%**。",
    "datasets": {
      "table": { // 喂未按计划出货明细 TOP10；sourceType=ai
        "slots": {
          "tableFields": [
            {
              "identifierCode": "订单编号",
              "label": "订单编号",
              "fieldType": "Dimension"
            },
            {
              "identifierCode": "客户",
              "label": "客户",
              "fieldType": "Dimension"
            },
            {
              "identifierCode": "订单名称",
              "label": "订单名称",
              "fieldType": "Dimension"
            },
            {
              "identifierCode": "区域",
              "label": "区域",
              "fieldType": "Dimension"
            },
            {
              "identifierCode": "产品部",
              "label": "产品部",
              "fieldType": "Dimension"
            },
            {
              "identifierCode": "应用领域",
              "label": "应用领域",
              "fieldType": "Dimension"
            },
            {
              "identifierCode": "产品类型",
              "label": "产品类型",
              "fieldType": "Dimension"
            },
            {
              "identifierCode": "电芯型号",
              "label": "电芯型号",
              "fieldType": "Dimension"
            },
            {
              "identifierCode": "计划出货电量（GWh）",
              "label": "计划出货电量（GWh）",
              "fieldType": "Indicator"
            },
            {
              "identifierCode": "计划出货时间",
              "label": "计划出货时间",
              "fieldType": "Dimension"
            },
            {
              "identifierCode": "滞留天数",
              "label": "滞留天数",
              "fieldType": "Indicator"
            },
            {
              "identifierCode": "销售代表",
              "label": "销售代表",
              "fieldType": "Dimension"
            }
          ]
        },
        "rows": [
          {
            "订单编号": "DD-202510-0001",
            "客户": "S1 战略大客户",
            "订单名称": "S1客户电网侧储能电站项目二期供货订单",
            "区域": "国内",
            "产品部": "国内电力产品部",
            "应用领域": "电力储能",
            "产品类型": "PACK",
            "电芯型号": "MB56",
            "计划出货电量（GWh）": {
              "formatValue": "0.17",
              "unit": "GWh",
              "value": 0.17
            },
            "计划出货时间": "2025-09-15",
            "滞留天数": {
              "formatValue": "46",
              "value": 46
            },
            "销售代表": "李强"
          },
          {
            "订单编号": "DD-202510-0122",
            "客户": "S3 战略大客户",
            "订单名称": "S3客户数据中心备电项目一期供货订单",
            "区域": "国内",
            "产品部": "AIDC产品部",
            "应用领域": "数据中心储能",
            "产品类型": "PACK",
            "电芯型号": "MB31",
            "计划出货电量（GWh）": {
              "formatValue": "0.10",
              "unit": "GWh",
              "value": 0.1
            },
            "计划出货时间": "2025-09-16",
            "滞留天数": {
              "formatValue": "45",
              "value": 45
            },
            "销售代表": "王芳"
          },
          {
            "订单编号": "DD-202510-0162",
            "客户": "S5 战略大客户",
            "订单名称": "S5客户海外储能电站项目二期供货订单",
            "区域": "国外",
            "产品部": "国际电力产品部",
            "应用领域": "电力储能",
            "产品类型": "电芯",
            "电芯型号": "LF668",
            "计划出货电量（GWh）": {
              "formatValue": "0.08",
              "unit": "GWh",
              "value": 0.08
            },
            "计划出货时间": "2025-09-17",
            "滞留天数": {
              "formatValue": "44",
              "value": 44
            },
            "销售代表": "孙倩"
          },
          {
            "订单编号": "DD-202510-0192",
            "客户": "K2 重要大客户",
            "订单名称": "K2客户工商业储能项目一期供货订单",
            "区域": "国外",
            "产品部": "非构网型产品部",
            "应用领域": "工商业储能",
            "产品类型": "PACK",
            "电芯型号": "LF100",
            "计划出货电量（GWh）": {
              "formatValue": "0.06",
              "unit": "GWh",
              "value": 0.06
            },
            "计划出货时间": "2025-09-18",
            "滞留天数": {
              "formatValue": "43",
              "value": 43
            },
            "销售代表": "张伟"
          },
          {
            "订单编号": "DD-202510-0002",
            "客户": "S1 战略大客户",
            "订单名称": "S1客户电网侧储能电站项目二期供货订单",
            "区域": "国内",
            "产品部": "国内电力产品部",
            "应用领域": "电力储能",
            "产品类型": "PACK",
            "电芯型号": "MB56",
            "计划出货电量（GWh）": {
              "formatValue": "0.16",
              "unit": "GWh",
              "value": 0.16
            },
            "计划出货时间": "2025-09-19",
            "滞留天数": {
              "formatValue": "42",
              "value": 42
            },
            "销售代表": "李强"
          },
          {
            "订单编号": "DD-202510-0123",
            "客户": "S3 战略大客户",
            "订单名称": "S3客户数据中心备电项目一期供货订单",
            "区域": "国内",
            "产品部": "AIDC产品部",
            "应用领域": "数据中心储能",
            "产品类型": "PACK",
            "电芯型号": "MB31",
            "计划出货电量（GWh）": {
              "formatValue": "0.10",
              "unit": "GWh",
              "value": 0.1
            },
            "计划出货时间": "2025-09-20",
            "滞留天数": {
              "formatValue": "41",
              "value": 41
            },
            "销售代表": "王芳"
          },
          {
            "订单编号": "DD-202510-0163",
            "客户": "S5 战略大客户",
            "订单名称": "S5客户海外储能电站项目二期供货订单",
            "区域": "国外",
            "产品部": "国际电力产品部",
            "应用领域": "电力储能",
            "产品类型": "电芯",
            "电芯型号": "LF668",
            "计划出货电量（GWh）": {
              "formatValue": "0.08",
              "unit": "GWh",
              "value": 0.08
            },
            "计划出货时间": "2025-09-21",
            "滞留天数": {
              "formatValue": "40",
              "value": 40
            },
            "销售代表": "孙倩"
          },
          {
            "订单编号": "DD-202510-0193",
            "客户": "K2 重要大客户",
            "订单名称": "K2客户工商业储能项目一期供货订单",
            "区域": "国外",
            "产品部": "非构网型产品部",
            "应用领域": "工商业储能",
            "产品类型": "PACK",
            "电芯型号": "LF100",
            "计划出货电量（GWh）": {
              "formatValue": "0.06",
              "unit": "GWh",
              "value": 0.06
            },
            "计划出货时间": "2025-09-22",
            "滞留天数": {
              "formatValue": "39",
              "value": 39
            },
            "销售代表": "张伟"
          }
        ]
      }
    }
  }
}
```

以上示例摘录前八条。

### 2.19计划偏差分析（新增）

位置：穿透式分析-交付节点-收入确认风险

示图：

![image.png](https://alidocs.oss-cn-zhangjiakou.aliyuncs.com/res/eonavxLD0jYNjqXx/img/c9f8dc02-d957-48f0-b4f4-079f660377ef.png)

入参示例（总裁视角和产品部视角只有viewpoint不一样）：

```plaintext
{
  "cardId": "plan-deviation", // AI 取数卡标识（计划偏差分析）
  "componentType": "ai-summary-card", // 组件类型，决定出参 schema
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
    "content": "**本年度累计计划内减量：12.7亿元**，涉及MB31（7.6亿元）、LF100L（1.2亿元）、MB56（0.9亿元）、其他型号（3.0亿元）；MB31的TOP3客户分别为S3 战略客户（1.6亿元）、S8 战略客户（1.6亿元）、K2 重点客户（1.2亿元）。\n**本年度累计计划外增量：25.0亿元**，涉及MB31（12.6亿元）、LF100L（6.7亿元）、其他型号（5.7亿元）；LF100L的TOP3客户分别为S2 战略客户（2.9亿元）、K3 重点客户（1.2亿元）、K5 重点客户（1.0亿元）。",
    "datasets": {
      "line": { // 喂计划偏差折线图；sourceType=ai；金额：亿元
        "slots": {
          "categoryAxis": [
            {
              "identifierCode": "月份",
              "label": "月份",
              "fieldType": "Dimension"
            }
          ],
          "valueAxis": [
            {
              "identifierCode": "计划内减量",
              "label": "计划内减量",
              "fieldType": "Indicator"
            },
            {
              "identifierCode": "计划外增量",
              "label": "计划外增量",
              "fieldType": "Indicator"
            }
          ]
        },
        "rows": [
          {
            "月份": "1月",
            "计划内减量": { "formatValue": "1.25", "unit": "亿元", "value": 1.25 },
            "计划外增量": { "formatValue": "2.53", "unit": "亿元", "value": 2.53 }
          },
          {
            "月份": "2月",
            "计划内减量": { "formatValue": "1.13", "unit": "亿元", "value": 1.13 },
            "计划外增量": { "formatValue": "2.36", "unit": "亿元", "value": 2.36 }
          },
          {
            "月份": "3月",
            "计划内减量": { "formatValue": "1.42", "unit": "亿元", "value": 1.42 },
            "计划外增量": { "formatValue": "2.65", "unit": "亿元", "value": 2.65 }
          },
          {
            "月份": "4月",
            "计划内减量": { "formatValue": "1.20", "unit": "亿元", "value": 1.2 },
            "计划外增量": { "formatValue": "2.48", "unit": "亿元", "value": 2.48 }
          },
          {
            "月份": "5月",
            "计划内减量": { "formatValue": "1.33", "unit": "亿元", "value": 1.33 },
            "计划外增量": { "formatValue": "2.31", "unit": "亿元", "value": 2.31 }
          },
          {
            "月份": "6月",
            "计划内减量": { "formatValue": "1.15", "unit": "亿元", "value": 1.15 },
            "计划外增量": { "formatValue": "2.58", "unit": "亿元", "value": 2.58 }
          },
          {
            "月份": "7月",
            "计划内减量": { "formatValue": "1.45", "unit": "亿元", "value": 1.45 },
            "计划外增量": { "formatValue": "2.41", "unit": "亿元", "value": 2.41 }
          },
          {
            "月份": "8月",
            "计划内减量": { "formatValue": "1.28", "unit": "亿元", "value": 1.28 },
            "计划外增量": { "formatValue": "2.63", "unit": "亿元", "value": 2.63 }
          },
          {
            "月份": "9月",
            "计划内减量": { "formatValue": "1.18", "unit": "亿元", "value": 1.18 },
            "计划外增量": { "formatValue": "2.46", "unit": "亿元", "value": 2.46 }
          },
          {
            "月份": "10月",
            "计划内减量": { "formatValue": "1.35", "unit": "亿元", "value": 1.35 },
            "计划外增量": { "formatValue": "2.58", "unit": "亿元", "value": 2.58 }
          }
        ]
      }
    }
  }
}
```

### 2.20全球储能市场规模趋势分析（新增）

位置：增长风险-市场

示图：

![image.png](https://alidocs.oss-cn-zhangjiakou.aliyuncs.com/res/eonavxLD0jYNjqXx/img/7c91d8cf-8374-4be1-b743-6f8fac5ccb72.png)

入参示例（总裁视角和产品部视角只有viewpoint不一样）：

```plaintext
{
  "cardId": "market-region-growth", // AI 取数卡标识（全球储能市场规模趋势分析）
  "componentType": "ai-summary-card", // 组件类型，决定出参 schema
  "filters": [
    {
      "identifierCode": "YWLN_D044", // 年度维度编码
      "operator": {
        "code": "BETWEEN", // 区间
        "type": "DATE" // 日期
      },
      "value": ["2026-01-01", "2030-12-31"], // 2026–2030 预测区间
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
    "title": "AI 分析 · 区域增长风险", // 卡片标题
    "content": "全球增速预计在 2029 年放缓至 **12.2%**，2030 年回升至 **15.7%**。\n**北美：**增速由 2028 年的 10.3% 降至 2029 年的 5.3%，同期美国电力储能规模下降。\n**中东：**2028 年规模同比下降 15.6%，主要受阿联酋和沙特电力储能下降影响。\n**大洋洲：**2027 年和 2029 年总规模同比下滑，小储预计从 2026 年的 10.46 GWh 降至 2030 年的 3.26 GWh。\n**亚太（不含中国）：**2030 年增速降至 40.6%，但全年新增规模仍扩大至 50.36 GWh。",
    "datasets": {
      "grouped-bar": { // 堆叠柱：大储/小储/其他 × 2026–2030
        "slots": {
          "categoryAxis": [
            { "identifierCode": "年份", "label": "年份", "fieldType": "Dimension" }
          ],
          "group": [
            { "identifierCode": "产品类型", "label": "产品类型", "fieldType": "Dimension", "groupDisplay": "stack" }
          ],
          "valueAxis": [
            { "identifierCode": "规模", "label": "规模", "fieldType": "Indicator" }
          ]
        },
        "rows": [
          { "年份": "2026年", "产品类型": "大储", "规模": { "value": 749.83, "unit": "GWh", "formatValue": "749.83" } },
          { "年份": "2027年", "产品类型": "大储", "规模": { "value": 863.43, "unit": "GWh", "formatValue": "863.43" } },
          { "年份": "2028年", "产品类型": "大储", "规模": { "value": 965.55, "unit": "GWh", "formatValue": "965.55" } },
          { "年份": "2029年", "产品类型": "大储", "规模": { "value": 1092.08, "unit": "GWh", "formatValue": "1092.08" } },
          { "年份": "2030年", "产品类型": "大储", "规模": { "value": 1275.73, "unit": "GWh", "formatValue": "1275.73" } },
          { "年份": "2026年", "产品类型": "小储", "规模": { "value": 51.22, "unit": "GWh", "formatValue": "51.22" } },
          { "年份": "2027年", "产品类型": "小储", "规模": { "value": 64.69, "unit": "GWh", "formatValue": "64.69" } },
          { "年份": "2028年", "产品类型": "小储", "规模": { "value": 79.56, "unit": "GWh", "formatValue": "79.56" } },
          { "年份": "2029年", "产品类型": "小储", "规模": { "value": 76.72, "unit": "GWh", "formatValue": "76.72" } },
          { "年份": "2030年", "产品类型": "小储", "规模": { "value": 79.03, "unit": "GWh", "formatValue": "79.03" } },
          { "年份": "2026年", "产品类型": "其他", "规模": { "value": 15.61, "unit": "GWh", "formatValue": "15.61" } },
          { "年份": "2027年", "产品类型": "其他", "规模": { "value": 19.03, "unit": "GWh", "formatValue": "19.03" } },
          { "年份": "2028年", "产品类型": "其他", "规模": { "value": 30.1, "unit": "GWh", "formatValue": "30.10" } },
          { "年份": "2029年", "产品类型": "其他", "规模": { "value": 37.11, "unit": "GWh", "formatValue": "37.11" } },
          { "年份": "2030年", "产品类型": "其他", "规模": { "value": 40.03, "unit": "GWh", "formatValue": "40.03" } }
        ]
      },
      "pivotTable": { // 区域×年份透视表；单位 GWh
        "slots": {
          "rowAxis": [
            { "identifierCode": "区域", "label": "区域", "fieldType": "Dimension" },
            { "identifierCode": "规模", "label": "规模", "fieldType": "Indicator" }
          ],
          "columnAxis": [
            { "identifierCode": "年份", "label": "年份", "fieldType": "Dimension" }
          ]
        },
        "rows": [
          { "区域": "中国", "年份": "2026年", "规模": { "value": 344.65, "unit": "GWh", "formatValue": "344.65" } },
          { "区域": "中国", "年份": "2027年", "规模": { "value": 382.04, "unit": "GWh", "formatValue": "382.04" } },
          { "区域": "中国", "年份": "2028年", "规模": { "value": 426.7, "unit": "GWh", "formatValue": "426.70" } },
          { "区域": "中国", "年份": "2029年", "规模": { "value": 468.05, "unit": "GWh", "formatValue": "468.05" } },
          { "区域": "中国", "年份": "2030年", "规模": { "value": 519.54, "unit": "GWh", "formatValue": "519.54" } },
          { "区域": "北美", "年份": "2026年", "规模": { "value": 172.44, "unit": "GWh", "formatValue": "172.44" } },
          { "区域": "北美", "年份": "2027年", "规模": { "value": 182.75, "unit": "GWh", "formatValue": "182.75" } },
          { "区域": "北美", "年份": "2028年", "规模": { "value": 201.57, "unit": "GWh", "formatValue": "201.57" } },
          { "区域": "北美", "年份": "2029年", "规模": { "value": 212.19, "unit": "GWh", "formatValue": "212.19" } },
          { "区域": "北美", "年份": "2030年", "规模": { "value": 237.32, "unit": "GWh", "formatValue": "237.32" } },
          { "区域": "南美", "年份": "2026年", "规模": { "value": 26.68, "unit": "GWh", "formatValue": "26.68" } },
          { "区域": "南美", "年份": "2027年", "规模": { "value": 35.24, "unit": "GWh", "formatValue": "35.24" } },
          { "区域": "南美", "年份": "2028年", "规模": { "value": 40.87, "unit": "GWh", "formatValue": "40.87" } },
          { "区域": "南美", "年份": "2029年", "规模": { "value": 44.37, "unit": "GWh", "formatValue": "44.37" } },
          { "区域": "南美", "年份": "2030年", "规模": { "value": 49.54, "unit": "GWh", "formatValue": "49.54" } },
          { "区域": "欧洲", "年份": "2026年", "规模": { "value": 105.71, "unit": "GWh", "formatValue": "105.71" } },
          { "区域": "欧洲", "年份": "2027年", "规模": { "value": 114.96, "unit": "GWh", "formatValue": "114.96" } },
          { "区域": "欧洲", "年份": "2028年", "规模": { "value": 126.55, "unit": "GWh", "formatValue": "126.55" } },
          { "区域": "欧洲", "年份": "2029年", "规模": { "value": 146.38, "unit": "GWh", "formatValue": "146.38" } },
          { "区域": "欧洲", "年份": "2030年", "规模": { "value": 167.87, "unit": "GWh", "formatValue": "167.87" } },
          { "区域": "亚太（含中亚，不含中国）", "年份": "2026年", "规模": { "value": 50.34, "unit": "GWh", "formatValue": "50.34" } },
          { "区域": "亚太（含中亚，不含中国）", "年份": "2027年", "规模": { "value": 76.54, "unit": "GWh", "formatValue": "76.54" } },
          { "区域": "亚太（含中亚，不含中国）", "年份": "2028年", "规模": { "value": 107.61, "unit": "GWh", "formatValue": "107.61" } },
          { "区域": "亚太（含中亚，不含中国）", "年份": "2029年", "规模": { "value": 158.79, "unit": "GWh", "formatValue": "158.79" } },
          { "区域": "亚太（含中亚，不含中国）", "年份": "2030年", "规模": { "value": 219.93, "unit": "GWh", "formatValue": "219.93" } },
          { "区域": "中东", "年份": "2026年", "规模": { "value": 55.26, "unit": "GWh", "formatValue": "55.26" } },
          { "区域": "中东", "年份": "2027年", "规模": { "value": 64.86, "unit": "GWh", "formatValue": "64.86" } },
          { "区域": "中东", "年份": "2028年", "规模": { "value": 54.76, "unit": "GWh", "formatValue": "54.76" } },
          { "区域": "中东", "年份": "2029年", "规模": { "value": 56.47, "unit": "GWh", "formatValue": "56.47" } },
          { "区域": "中东", "年份": "2030年", "规模": { "value": 68.91, "unit": "GWh", "formatValue": "68.91" } },
          { "区域": "非洲", "年份": "2026年", "规模": { "value": 23.81, "unit": "GWh", "formatValue": "23.81" } },
          { "区域": "非洲", "年份": "2027年", "规模": { "value": 36.94, "unit": "GWh", "formatValue": "36.94" } },
          { "区域": "非洲", "年份": "2028年", "规模": { "value": 42.8, "unit": "GWh", "formatValue": "42.80" } },
          { "区域": "非洲", "年份": "2029年", "规模": { "value": 45.11, "unit": "GWh", "formatValue": "45.11" } },
          { "区域": "非洲", "年份": "2030年", "规模": { "value": 53.54, "unit": "GWh", "formatValue": "53.54" } },
          { "区域": "大洋洲", "年份": "2026年", "规模": { "value": 31.7, "unit": "GWh", "formatValue": "31.70" } },
          { "区域": "大洋洲", "年份": "2027年", "规模": { "value": 30.71, "unit": "GWh", "formatValue": "30.71" } },
          { "区域": "大洋洲", "年份": "2028年", "规模": { "value": 33.97, "unit": "GWh", "formatValue": "33.97" } },
          { "区域": "大洋洲", "年份": "2029年", "规模": { "value": 33.4, "unit": "GWh", "formatValue": "33.40" } },
          { "区域": "大洋洲", "年份": "2030年", "规模": { "value": 35.67, "unit": "GWh", "formatValue": "35.67" } },
          { "区域": "其他", "年份": "2026年", "规模": { "value": 6.07, "unit": "GWh", "formatValue": "6.07" } },
          { "区域": "其他", "年份": "2027年", "规模": { "value": 23.11, "unit": "GWh", "formatValue": "23.11" } },
          { "区域": "其他", "年份": "2028年", "规模": { "value": 40.38, "unit": "GWh", "formatValue": "40.38" } },
          { "区域": "其他", "年份": "2029年", "规模": { "value": 41.15, "unit": "GWh", "formatValue": "41.15" } },
          { "区域": "其他", "年份": "2030年", "规模": { "value": 42.47, "unit": "GWh", "formatValue": "42.47" } },
          { "区域": "总计", "年份": "2026年", "规模": { "value": 816.66, "unit": "GWh", "formatValue": "816.66" } },
          { "区域": "总计", "年份": "2027年", "规模": { "value": 947.15, "unit": "GWh", "formatValue": "947.15" } },
          { "区域": "总计", "年份": "2028年", "规模": { "value": 1075.21, "unit": "GWh", "formatValue": "1075.21" } },
          { "区域": "总计", "年份": "2029年", "规模": { "value": 1205.91, "unit": "GWh", "formatValue": "1205.91" } },
          { "区域": "总计", "年份": "2030年", "规模": { "value": 1394.79, "unit": "GWh", "formatValue": "1394.79" } }
        ]
      }
    }
  }
}
```

### 2.21全球市场份额分析（新增）

位置：增长风险-市场

示图：

![image.png](https://alidocs.oss-cn-zhangjiakou.aliyuncs.com/res/eonavxLD0jYNjqXx/img/27edbcf3-4959-4233-bf5c-3623cdf88305.png)

入参示例（总裁视角和产品部视角只有viewpoint不一样）：

```plaintext
{
  "cardId": "market-share", // AI 取数卡标识（全球市场份额分析）
  "componentType": "ai-summary-card", // 组件类型，决定出参 schema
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
    "content": "**全球出货：**截至本月累计出货 **774** GWh。最近三个月出货依次为 **92、87、96** GWh，上月环比下降 **5.4%**，本月环比增长 **10.3%**。\n**TOP3 分析：**最近三个月宁德时代、厦门海辰和 EVE 的合计出货份额分别为 **25.5%**、**11.6%**、**10.5%**。宁德时代月度份额依次为 26.09%、24.14%、26.25%，本月明显回升。厦门海辰依次为 11.4%、11.5%、11.8%，连续上升。EVE 依次为 10.4%、10.7%、10.5%，本月出货环比增 **8.6%**，低于全球出货增速，份额小幅回落，距厦门海辰 **1.25** 个百分点。\n**其他厂商：**中创新航最近三个月出货依次为 6.2、6.4、7.2 GWh，持续增长，本月份额为 **7.5%**。楚能新能源同期出货依次为 6.0、6.2、6.8 GWh，值得关注。",
    "datasets": {
      "grouped-line": { // 喂 TOP3 份额分组折线；月份+厂商两维
        "slots": {
          "categoryAxis": [
            { "identifierCode": "月份", "label": "月份", "fieldType": "Dimension" }
          ],
          "group": [
            { "identifierCode": "厂商", "label": "厂商", "fieldType": "Dimension" }
          ],
          "valueAxis": [
            { "identifierCode": "份额", "label": "份额", "fieldType": "Indicator" }
          ]
        },
        "rows": [
          { "月份": "1月", "厂商": "宁德时代", "份额": { "value": 23.61, "unit": "%", "formatValue": "23.61" } },
          { "月份": "1月", "厂商": "厦门海辰", "份额": { "value": 10, "unit": "%", "formatValue": "10.00" } },
          { "月份": "1月", "厂商": "EVE", "份额": { "value": 9.34, "unit": "%", "formatValue": "9.34" } },
          { "月份": "2月", "厂商": "宁德时代", "份额": { "value": 24.55, "unit": "%", "formatValue": "24.55" } },
          { "月份": "2月", "厂商": "厦门海辰", "份额": { "value": 10.36, "unit": "%", "formatValue": "10.36" } },
          { "月份": "2月", "厂商": "EVE", "份额": { "value": 9.64, "unit": "%", "formatValue": "9.64" } },
          { "月份": "3月", "厂商": "宁德时代", "份额": { "value": 23.82, "unit": "%", "formatValue": "23.82" } },
          { "月份": "3月", "厂商": "厦门海辰", "份额": { "value": 10.44, "unit": "%", "formatValue": "10.44" } },
          { "月份": "3月", "厂商": "EVE", "份额": { "value": 10.15, "unit": "%", "formatValue": "10.15" } },
          { "月份": "4月", "厂商": "宁德时代", "份额": { "value": 23.56, "unit": "%", "formatValue": "23.56" } },
          { "月份": "4月", "厂商": "厦门海辰", "份额": { "value": 10.68, "unit": "%", "formatValue": "10.68" } },
          { "月份": "4月", "厂商": "EVE", "份额": { "value": 9.86, "unit": "%", "formatValue": "9.86" } },
          { "月份": "5月", "厂商": "宁德时代", "份额": { "value": 23.59, "unit": "%", "formatValue": "23.59" } },
          { "月份": "5月", "厂商": "厦门海辰", "份额": { "value": 10.77, "unit": "%", "formatValue": "10.77" } },
          { "月份": "5月", "厂商": "EVE", "份额": { "value": 10.13, "unit": "%", "formatValue": "10.13" } },
          { "月份": "6月", "厂商": "宁德时代", "份额": { "value": 22.89, "unit": "%", "formatValue": "22.89" } },
          { "月份": "6月", "厂商": "厦门海辰", "份额": { "value": 10.84, "unit": "%", "formatValue": "10.84" } },
          { "月份": "6月", "厂商": "EVE", "份额": { "value": 10.36, "unit": "%", "formatValue": "10.36" } },
          { "月份": "7月", "厂商": "宁德时代", "份额": { "value": 24.07, "unit": "%", "formatValue": "24.07" } },
          { "月份": "7月", "厂商": "厦门海辰", "份额": { "value": 10.86, "unit": "%", "formatValue": "10.86" } },
          { "月份": "7月", "厂商": "EVE", "份额": { "value": 8.89, "unit": "%", "formatValue": "8.89" } },
          { "月份": "8月", "厂商": "宁德时代", "份额": { "value": 26.09, "unit": "%", "formatValue": "26.09" } },
          { "月份": "8月", "厂商": "厦门海辰", "份额": { "value": 11.41, "unit": "%", "formatValue": "11.41" } },
          { "月份": "8月", "厂商": "EVE", "份额": { "value": 10.43, "unit": "%", "formatValue": "10.43" } },
          { "月份": "9月", "厂商": "宁德时代", "份额": { "value": 24.14, "unit": "%", "formatValue": "24.14" } },
          { "月份": "9月", "厂商": "厦门海辰", "份额": { "value": 11.49, "unit": "%", "formatValue": "11.49" } },
          { "月份": "9月", "厂商": "EVE", "份额": { "value": 10.69, "unit": "%", "formatValue": "10.69" } },
          { "月份": "10月", "厂商": "宁德时代", "份额": { "value": 26.25, "unit": "%", "formatValue": "26.25" } },
          { "月份": "10月", "厂商": "厦门海辰", "份额": { "value": 11.77, "unit": "%", "formatValue": "11.77" } },
          { "月份": "10月", "厂商": "EVE", "份额": { "value": 10.52, "unit": "%", "formatValue": "10.52" } }
        ]
      },
      "pivotTable": { // 喂出货量透视表；月份+厂商两维，含全球
        "slots": {
          "rowAxis": [
            { "identifierCode": "厂商", "label": "厂商", "fieldType": "Dimension" },
            { "identifierCode": "出货量", "label": "出货量", "fieldType": "Indicator" }
          ],
          "columnAxis": [
            { "identifierCode": "月份", "label": "月份", "fieldType": "Dimension" }
          ]
        },
        "rows": [
          { "月份": "1月", "厂商": "全球", "出货量": { "value": 61, "unit": "GWh", "formatValue": "61.0" } },
          { "月份": "1月", "厂商": "宁德时代", "出货量": { "value": 14.4, "unit": "GWh", "formatValue": "14.4" } },
          { "月份": "1月", "厂商": "厦门海辰", "出货量": { "value": 6.1, "unit": "GWh", "formatValue": "6.1" } },
          { "月份": "1月", "厂商": "EVE", "出货量": { "value": 5.7, "unit": "GWh", "formatValue": "5.7" } },
          { "月份": "2月", "厂商": "全球", "出货量": { "value": 55, "unit": "GWh", "formatValue": "55.0" } },
          { "月份": "2月", "厂商": "宁德时代", "出货量": { "value": 13.5, "unit": "GWh", "formatValue": "13.5" } },
          { "月份": "2月", "厂商": "厦门海辰", "出货量": { "value": 5.7, "unit": "GWh", "formatValue": "5.7" } },
          { "月份": "2月", "厂商": "EVE", "出货量": { "value": 5.3, "unit": "GWh", "formatValue": "5.3" } },
          { "月份": "3月", "厂商": "全球", "出货量": { "value": 68, "unit": "GWh", "formatValue": "68.0" } },
          { "月份": "3月", "厂商": "宁德时代", "出货量": { "value": 16.2, "unit": "GWh", "formatValue": "16.2" } },
          { "月份": "3月", "厂商": "厦门海辰", "出货量": { "value": 7.1, "unit": "GWh", "formatValue": "7.1" } },
          { "月份": "3月", "厂商": "EVE", "出货量": { "value": 6.9, "unit": "GWh", "formatValue": "6.9" } },
          { "月份": "4月", "厂商": "全球", "出货量": { "value": 73, "unit": "GWh", "formatValue": "73.0" } },
          { "月份": "4月", "厂商": "宁德时代", "出货量": { "value": 17.2, "unit": "GWh", "formatValue": "17.2" } },
          { "月份": "4月", "厂商": "厦门海辰", "出货量": { "value": 7.8, "unit": "GWh", "formatValue": "7.8" } },
          { "月份": "4月", "厂商": "EVE", "出货量": { "value": 7.2, "unit": "GWh", "formatValue": "7.2" } },
          { "月份": "5月", "厂商": "全球", "出货量": { "value": 78, "unit": "GWh", "formatValue": "78.0" } },
          { "月份": "5月", "厂商": "宁德时代", "出货量": { "value": 18.4, "unit": "GWh", "formatValue": "18.4" } },
          { "月份": "5月", "厂商": "厦门海辰", "出货量": { "value": 8.4, "unit": "GWh", "formatValue": "8.4" } },
          { "月份": "5月", "厂商": "EVE", "出货量": { "value": 7.9, "unit": "GWh", "formatValue": "7.9" } },
          { "月份": "6月", "厂商": "全球", "出货量": { "value": 83, "unit": "GWh", "formatValue": "83.0" } },
          { "月份": "6月", "厂商": "宁德时代", "出货量": { "value": 19, "unit": "GWh", "formatValue": "19.0" } },
          { "月份": "6月", "厂商": "厦门海辰", "出货量": { "value": 9, "unit": "GWh", "formatValue": "9.0" } },
          { "月份": "6月", "厂商": "EVE", "出货量": { "value": 8.6, "unit": "GWh", "formatValue": "8.6" } },
          { "月份": "7月", "厂商": "全球", "出货量": { "value": 81, "unit": "GWh", "formatValue": "81.0" } },
          { "月份": "7月", "厂商": "宁德时代", "出货量": { "value": 19.5, "unit": "GWh", "formatValue": "19.5" } },
          { "月份": "7月", "厂商": "厦门海辰", "出货量": { "value": 8.8, "unit": "GWh", "formatValue": "8.8" } },
          { "月份": "7月", "厂商": "EVE", "出货量": { "value": 7.2, "unit": "GWh", "formatValue": "7.2" } },
          { "月份": "8月", "厂商": "全球", "出货量": { "value": 92, "unit": "GWh", "formatValue": "92.0" } },
          { "月份": "8月", "厂商": "宁德时代", "出货量": { "value": 24, "unit": "GWh", "formatValue": "24.0" } },
          { "月份": "8月", "厂商": "厦门海辰", "出货量": { "value": 10.5, "unit": "GWh", "formatValue": "10.5" } },
          { "月份": "8月", "厂商": "EVE", "出货量": { "value": 9.6, "unit": "GWh", "formatValue": "9.6" } },
          { "月份": "9月", "厂商": "全球", "出货量": { "value": 87, "unit": "GWh", "formatValue": "87.0" } },
          { "月份": "9月", "厂商": "宁德时代", "出货量": { "value": 21, "unit": "GWh", "formatValue": "21.0" } },
          { "月份": "9月", "厂商": "厦门海辰", "出货量": { "value": 10, "unit": "GWh", "formatValue": "10.0" } },
          { "月份": "9月", "厂商": "EVE", "出货量": { "value": 9.3, "unit": "GWh", "formatValue": "9.3" } },
          { "月份": "10月", "厂商": "全球", "出货量": { "value": 96, "unit": "GWh", "formatValue": "96.0" } },
          { "月份": "10月", "厂商": "宁德时代", "出货量": { "value": 25.2, "unit": "GWh", "formatValue": "25.2" } },
          { "月份": "10月", "厂商": "厦门海辰", "出货量": { "value": 11.3, "unit": "GWh", "formatValue": "11.3" } },
          { "月份": "10月", "厂商": "EVE", "出货量": { "value": 10.1, "unit": "GWh", "formatValue": "10.1" } }
        ]
      }
    }
  }
}
```

## 3.AI获取列表数据

### 3.1商机转化风险明细分析√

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

### 3.2商机流失风险明细分析√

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

### 3.3收入确认风险明细分析（已删）

位置：穿透式分析-交付节点-收入确认风险

示图：![image.png](https://alidocs.oss-cn-zhangjiakou.aliyuncs.com/res/eonavxLD0jYNjqXx/img/d4e70072-3b0b-4b04-904b-2d06b923073e.png)

入参-总裁视角：

出参：

入参-产品部视角：

## 4.AI风险洞察卡片组-根因分析卡片

### 4.1增长风险(1211改- 【新增】切换模版 id)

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
        "risk": "全球储能市场规模增速预计阶段性放缓，EVE 市场份额未见明显增长。", // 「风险」正文；数字 **加粗**
        "rootCause": "全球规模：2026–2030 年预计由 **816.66** 增至 **1,394.79** GWh。2029 年全球增速降至 **12.2%**，北美增速回落，中东大储波动，大洋洲小储持续收缩。\nEVE 与友商：最近三个月宁德时代、厦门海辰和 EVE 的合计出货份额分别为 **25.5%**、**11.6%**、**10.5%**。宁德时代月度份额依次为 26.09%、24.14%、26.25%，本月明显回升。厦门海辰依次为 11.4%、11.5%、11.8%，连续上升。EVE 依次为 10.4%、10.7%、10.5%，本月出货环比增 **8.6%**，低于全球出货增速，份额小幅回落，距厦门海辰 **1.25** 个百分点。中创新航最近三个月出货依次为 6.2、6.4、7.2 GWh，持续增长，本月份额为 **7.5%**。楚能新能源同期出货依次为 6.0、6.2、6.8 GWh，值得关注。", // 「根因分析」
        "templateId": "2130840254333915137" // 【新增】切换模版 id，点击该卡时切到对应明细模版
      },
      {
        "id": "customer", // 稳定 key
        "title": "【客户】", // 卡标题
        "level": 4, // L4 重大
        "levelLabel": "L4（重大）", // 徽章展示全文，原样渲染
        "confidence": "中", // 置信度
        "risk": "**7**家战略客户和**3**家重点客户本年无预测；**13**家战略客户和**7**家重点客户仍有商机未签署，影响年度目标覆盖。", // 「风险」正文
        "rootCause": "**7**家本年无预测战略客户中，目标较大的是S8（**0.80** GWh）、S20（**0.70** GWh）、S15（**0.60** GWh）。查看商机明细中，**13**家战略客户、**7**家重点客户的**40**个商机仍处于商机获取或技术交流阶段，预测电量合计**4.82** GWh，占未签单商机预测电量的**77.9%**。", // 「根因分析」
        "templateId": "2130841647564263425" // 【新增】切换模版 id
      },
      {
        "id": "opportunity", // 稳定 key
        "title": "【商机】", // 卡标题
        "level": 4, // L4 重大
        "levelLabel": "L4（重大）", // 徽章展示全文，原样渲染
        "confidence": "中", // 置信度
        "risk": "有效商机预测 **79.9** GWh，覆盖年度目标 **87.8%**（建议值：**120%**）。", // 「风险」正文
        "rootCause": "产品部中AIDC产品部覆盖缺口最大，为 **9.97** GWh（年度目标 **10.84** GWh，本年度总预测 **0.87** GWh）；区域中华东覆盖缺口最大，为 **3.99** GWh（年度目标 **17.97** GWh，本年度总预测 **13.98** GWh）；客户中S1 战略客户覆盖缺口最大，为 **3.42** GWh（年度目标 **10.84** GWh，本年度总预测 **7.42** GWh）；产品中MB56覆盖缺口最大，为 **4.28** GWh（年度目标 **19.97** GWh，本年度总预测 **15.69** GWh）。区域、客户及产品预测分解为原型示例。", // 「根因分析」
        "templateId": "2130853939575308289" // 【新增】切换模版 id
      },
      {
        "id": "launch", // 稳定 key
        "title": "【推新】", // 卡标题
        "level": 3, // L3 高
        "levelLabel": "L3（高）", // 徽章展示全文，原样渲染
        "confidence": "中", // 置信度
        "risk": "系统类商机占比 **12%**（低于20%），重点产品商机占比 **42%**（低于50%），新产品LF356商机占比仅 **2%**（低于5%）。", // 「风险」正文
        "rootCause": "", // 「根因分析」
        "templateId": "2130861804440567810" // 【新增】切换模版 id
      }
    ]
  }
}
```

### 4.2转化风险(1211改- 【新增】切换模版 id)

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
        "risk": "超期未完成 **12.0** GWh（涉及 **24** 个商机）；严重超期 **5.0** GWh（涉及 **10** 个商机），最长滞留 **65** 天。", // 「风险」正文；数字 **加粗**
        "rootCause": "超期未完成的 **24** 个商机均未完成客户组织架构确认，其中 **12** 个还未完成销售预测创建或更新；严重超期的 **10** 个商机已完成需求输入及销售预测，仍停留在客户组织架构确认环节。", // 「根因分析」
        "templateId": "2130905319807696898" // 【新增】切换模版 id，点击该卡时切到对应明细模版
      },
      {
        "id": "tech-exchange", // 稳定 key
        "title": "【技术交流】", // 卡标题
        "level": 3, // L3 高
        "levelLabel": "L3（高）", // 徽章展示全文，原样渲染
        "confidence": "中", // 置信度
        "risk": "超期未完成 **10.3** GWh（涉及 **24** 个商机）；严重超期 **3.8** GWh（涉及 **9** 个商机），最长滞留 **17** 天。", // 「风险」正文
        "rootCause": "超期未完成的 **24** 个商机均未完成报价申请，其中 **16** 个还未完成送样评审；严重超期的 **9** 个商机均未完成报价申请，其中 **6** 个还未完成送样评审。", // 「根因分析」
        "templateId": "2130908147276103681" // 【新增】切换模版 id
      },
      {
        "id": "quote", // 稳定 key
        "title": "【报价】", // 卡标题
        "level": 2, // L2 关注
        "levelLabel": "L2（关注）", // 徽章展示全文，原样渲染
        "confidence": "中", // 置信度
        "risk": "**5.6** GWh 的报价周期超过 **7** 天（涉及 **7** 个商机，最长报价周期 **15** 天）。", // 「风险」正文
        "rootCause": "报价超期涉及的电量主要集中在大客户，**4** 单合计 **4.70** GWh，占超期报价电量的 **83.9%**；另从询价次数看，**3** 单在近三个月内存在重复询价，当前报价周期为 **11**—**15** 天。", // 「根因分析」
        "templateId": "2130909103501918210" // 【新增】切换模版 id
      },
      {
        "id": "solution-push", // 稳定 key
        "title": "【方案推动】", // 卡标题
        "level": 3, // L3 高
        "levelLabel": "L3（高）", // 徽章展示全文，原样渲染
        "confidence": "中", // 置信度
        "risk": "超期未完成 **9.7** GWh（涉及 **22** 个商机）；严重超期 **3.5** GWh（涉及 **8** 个商机），最长滞留 **37** 天。", // 「风险」正文
        "rootCause": "超期未完成的 **22** 个商机均未签署质保协议；严重超期的 **8** 个商机均未签署质保协议及技术协议或规格书。", // 「根因分析」
        "templateId": "2130910624956334082" // 【新增】切换模版 id
      },
      {
        "id": "bid", // 稳定 key
        "title": "【投标】", // 卡标题
        "level": 3, // L3 高
        "levelLabel": "L3（高）", // 徽章展示全文，原样渲染
        "confidence": "中", // 置信度
        "risk": "本年度中标率 **49%**（低于 **50%**），同比降 **11** pct（超 **10%**）；丢标 **4.1** GWh（**4** 个商机），弃标 **1.1** GWh（**1** 个商机）。", // 「风险」正文
        "rootCause": "丢标项目中，**3** 项存在报价或商务条件问题，合计 **3.20** GWh，其中 AIDC 整站储能项目还存在技术方案与投标版本未对齐的问题；另 **1** 项因承诺交期不满足招标要求而丢标。**1** 项弃标项目因交付条件未满足，在评审后主动退出。", // 「根因分析」
        "templateId": "2130911646344855553" // 【新增】切换模版 id
      },
      {
        "id": "contract-sign", // 稳定 key
        "title": "【合同签订】", // 卡标题
        "level": 3, // L3 高
        "levelLabel": "L3（高）", // 徽章展示全文，原样渲染
        "confidence": "中", // 置信度
        "risk": "未签合同 **2.3** GWh（涉及 **4** 个商机），重点跟踪签约周期超过上期基数的项目；已签合同满 **30** 天仍未形成正式订单 **3** 份，涉及 **0.50** GWh／**1.75** 亿元，平均停留 **37.0** 天（最长 **45** 天）。", // 「风险」正文
        "rootCause": "未签合同的推进堵点集中在已中标待签环节，明细中 **2** 个项目分别滞留 **41** 天、**33** 天；已签满 **30** 天仍未建单的合同中，**2** 份为 PACK 项目，合计 **0.38** GWh，占该类未建单合同电量的 **76.0%**，主要停留在签约后转订单环节。", // 「根因分析」
        "templateId": "2130912652461916161" // 【新增】切换模版 id
      }
    ]
  }
}
```

## 5.AI风险分析卡片组

### 5.1商机（1211改- cardId，node区分不同节点）

位置：穿透式问题分析-头盔图商机节点点击

示图：

![image.png](https://alidocs.oss-cn-zhangjiakou.aliyuncs.com/res/eonavxLD0jYNjqXx/img/fd594060-6052-4818-aa42-a71250ccf69b.png)

入参-总裁视角：

```plaintext
{
  "cardId": "opportunity-order-delivery-analysis",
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
  },
  "node": {
    "nodeId": "2109840325158682625", // 头盔节点 id
    "nodeName": "商机" // 头盔节点名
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

入参-产品部视角（viewpoint不一样值，注意这里返回也不一样）：

```plaintext
{
  "cardId": "opportunity-order-delivery-analysis",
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

### 5.2订单（1211改- cardId，node区分不同节点）

位置：穿透式问题分析-头盔图订单节点点击

示图：![image.png](https://alidocs.oss-cn-zhangjiakou.aliyuncs.com/res/eonavxLD0jYNjqXx/img/728c8425-bb7a-4e79-844f-d1288eefd390.png)

入参：

```plaintext
{
  "cardId": "opportunity-order-delivery-analysis",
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

入参-产品部视角（viewpoint不一样值）：

```plaintext
{
  "cardId": "opportunity-order-delivery-analysis",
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

### 5.3交付（1211改- cardId，node区分不同节点）

位置：穿透式问题分析-头盔图订单节点点击

示图：

![image.png](https://alidocs.oss-cn-zhangjiakou.aliyuncs.com/res/eonavxLD0jYNjqXx/img/73b52e09-9099-4751-88ae-1d3a78aceea8.png)

入参：

```plaintext
{
  "cardId": "opportunity-order-delivery-analysis",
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

入参-产品部视角（viewpoint不一样值）：

```plaintext
{
  "cardId": "opportunity-order-delivery-analysis",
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