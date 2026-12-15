# eimosp-ontology-agentic-analytics 变更记录（2026-12-14 至 2026-12-18）

> 本文档记录 2026-12-14（周一）至 2026-12-18（周五）当周的最终变更。
> 建立于 2026-12-14，按周直接维护。

## 维护规则

- 当周变更直接写入本文档。
- 相关修改合并为一条记录，记录截至当周的最终行为。

## 储小策助手复用智能分析

- 2026-12-14，Cockpit 独立助手、嵌入对话和卡片深度分析接入 Workbench 的分析 SOP 与工具。储能经营口径由 Skill 提供，登记查询与按证据下钻由共享工具访问绑定的储能数据源。支持命中本体查看和扩散，旧工具退出新会话执行，历史回看、续聊与待澄清恢复继续使用原 PostgreSQL 会话。涉及 `bi_agent/analysis360`、`bi_agent/tools`、`bi_agent/web/app.py` 和 AgentKit。
- 2026-12-15，Cockpit 嵌入会话按 iframe 可见高度显示，消息区独立滚动，输入框贴合可见区域底边。独立助手的「返回主页」优先返回打开它的前端，保留同标签页历史中的路径和筛选条件。涉及 AgentKit、Cockpit 首页布局及嵌入规格。

## DeepSeek reasoning_content 回传报错兼容

- 2026-12-15，`bi_agent/llm/deepseek_compat.py` 扩大 reasoning 协议错误的识别文案：除 `passed back / missing / required` 外，`must be provided / must be returned` 等 400 也会触发历史工具轮次转只读观测并关闭 thinking 的重试。
- 继续使用 OpenAI Chat Completions 兼容链路（不使用已确认异常的 `/v1/messages`）；历史缺少 `reasoning_content` 的工具轮次会以 user 观测回放，避免 DeepSeek 400。
- 验证：`tests/test_deepseek_protocol_fallback.py` 14 项通过。

## 数据库操作手册

- 2026-12-15，新增 `docs/database-operations.md`，覆盖 Workbench 和 Cockpit 会话、对话附件、PG 卡片结果及 SQLite 卡片发布的表结构、字段、只读巡检和写入入口。记录当前组件查询与正式发布使用的数据集，便于排查写入后未展示。

## 储小策 V1.6 双视角卡片生成全量接入

- 2026-12-15，按亿纬锂能四份工作簿（总裁/产品部 V1.6 需求说明书与两份本体工作簿）补全 38 条 AI 分析需求对应的 24 个 `cardId`、26 个查询范围的正式生成逻辑。新增规则层、证据模型及增长、转化、客户、订单/结构、交付、概览六组 builder；数值、阈值和 L1–L4 等级由程序确定性计算，缺失分档（系统类/新产品推新、合同签订整卡、仅严重超期触发的平均转化周期）不补造等级。
- 两个视角共用同一管线，按各自需求/本体区分组织维度标签（产品部/销售部）、客户分级统计范围（总裁两类/产品部四类）、组织结构维度（区域国内海外/销售部运营商集成商）、结构风险关注主体和总裁视角市场排名下降 L4 条件；差异与边界约定写入 `docs/specs/chuxiaoce-v16-component-publisher.md`。
- 卡片读取默认数据集由 `prototype` 切换为 `published`；原型样例继续隔离在 `prototype`。`API/provided/cockpit-component-results.md` 同步夜间发布范围与证据字段说明。
- 主要文件：`bi_agent/cockpit/component_{rules,evidence,format,growth,customers,conversion,orders,delivery,overview,market,publisher}.py`、`bi_agent/cockpit/component_results.py`、`tests/test_cockpit_component_v16.py` 及组件测试。
- 验证：`tests/test_cockpit_component_v16.py`、`tests/test_cockpit_component_publisher.py`、`tests/test_cockpit_component_results.py` 共 44 项通过，7 项数据库测试因缺少 `COCKPIT_TEST_PG_DSN` 跳过。
