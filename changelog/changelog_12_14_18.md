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
