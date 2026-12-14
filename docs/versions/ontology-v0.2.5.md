# 智能分析 ontology-v0.2.5

## 基本信息

- 版本：`ontology-v0.2.5`
- 定版日期：`2026-11-25`
- 状态：正式版（历史版本）
- 版本位次：**PATCH**（`ontology-v0.2.4` → `ontology-v0.2.5`），用户明确授权发布
- 定版提交：`ontology-v0.2.5` tag 指向的提交（发布记录见 GitLab Release）
- Git Tag：`ontology-v0.2.5`（annotated）
- GitLab Release：[智能分析 ontology-v0.2.5](https://gitlab.boulderaitech.com/ai-team/eimosp-ontology-agentic-analytics/-/releases/ontology-v0.2.5)

## 版本概览

`ontology-v0.2.5` 是本轮 AgentKit 工作台 PATCH：`/workbench` 切到 AgentKit 新版，`/workbench-legacy` 原样恢复 demo2 时期旧版；同一服务、同一进程提供两个入口，不新增端口或容器。

## 主要变化

- 入口：`/`、`/workbench`、`/workbench-agentkit` 统一为 AgentKit 工作台；`/workbench-legacy` 字节级恢复 demo2 构建（提交 `07ac670`，资源在 `static/vendor/antd-legacy`）。
- 运行时：接入 `@assistant-ui/react` 外部状态运行时，Composer 受 assistant-ui 控制；上游 AgentKit 组件按固定提交 `b8df86df…` 导入并按文件适配（工具折叠组、Markdown 正文）。
- 结果与本体：右栏按真实 `tool_result` 契约渲染表格、柱/折线/饼图、多维下钻、证据与去重本体命中；命中可打开 `/api/ontology/subgraph` 子图。
- 看板与会话：按轮分组的结果看板；缺失值保留为「—」；会话保存/恢复结构化轮次（上限 200 KB/40 轮），恢复后追问不再冲突，打开旧会话不会覆盖原快照。
- V6.1 交接：`/api/chat` 接收并校验 `scope`（锚点/期间/筛选/证据），首帧返回 `scope_accepted`；同一交接刷新复用会话并重开该卡会话。
- 交互与修复：澄清多选续流按新请求 `turn_id` 归并；报告附件分析；模型名与阶段播报；输入框/侧栏布局打磨；DeepSeek reasoning 协议拒绝重试。

## 验证

- 前端 Node 测试 185 项通过（含 8 项 jsdom 端到端：挂载、发送、停止、交接范围与刷新会话、历史恢复、澄清续流、按轮看板、卡片刷新重开）。
- 后端专项：路由/范围/历史/入口 28 项通过；会话存储回归 24 项通过。
- 版本一致性测试（`tests/test_versioning_policy.py`、`tests/test_ontology_version_rename_red.py`、版本相关回归）在本次版本号变更后运行通过。
- 本机真实服务与 34 预览实例已复验 `/workbench` 与 `/workbench-legacy` 由同一进程提供。

## 边界

- 定版提交位于临时分支 `feature/agentkit-ontology-workbench-spec`；合入 `master` 需经 `tianzijing` review 的 Merge Request，本版本不包含 master 合并动作。
- 不含真实 PACK 销售数据的端到端验收与 V6.1 真机宿主联调（需已核准的目标环境）。
- 本次发布不触发部署；34 上的 8766 预览实例为独立验证实例，不属于本版本发版动作。

## 相关记录

- 上一版本：[ontology-v0.2.4](./ontology-v0.2.4.md)
- 下一版本：[ontology-v0.3.0](./ontology-v0.3.0.md)
- 版本规范：[语义化版本与正式发布规范](./versioning-policy.md)
