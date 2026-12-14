# 版本历史

正式版本说明按版本号独立维护。工程变更记录只按周维护，统一写入
[changelog](../../changelog/) 下的当前周文件（如 `changelog_9_7_11.md`），
不再创建日报。

- 当前版本：`ontology-v0.3.6`
- 当前 tag 与 Release：`ontology-v0.3.6`（2026-12-14 定版提交 `078e8b3`；tag 与 Release 由发布任务创建）；上一收口 `ontology-v0.3.5`（2026-12-11，`0deb56a`，组件契约 1211）。历史版本见下表。
- 版本线：`ontology-v0.0.1`–`ontology-v0.0.10` → `ontology-v0.1.0` → `ontology-v0.1.1`–`ontology-v0.1.10` → `ontology-v0.2.0`–`ontology-v0.2.5` → `ontology-v0.3.0`–`ontology-v0.3.6`。
- 版本规则：[语义化版本与正式发布规范](./versioning-policy.md)
- 分支模型与 PR 合并流程：[Git 分支与合并工作流规范](../git-branch-workflow.md)
- 版本号由变更性质决定，不按日期机械递增；commit、push、部署不自动触发版本升级。
- 2026-09-29 起版本族由 `v0.1.x` 切换为 `ontology-v0.0.x`：`v0.1.0`–`v0.1.9` 按顺序
  映射为 `ontology-v0.0.1`–`ontology-v0.0.10`，tag 指向的原定版 commit 未变；映射表与
  一次性授权见 `docs/specs/ontology-version-rename-and-rebuild.md`。
- 原本只有 tag、没有版本文档的版本（原 `v0.1.3`–`v0.1.7`），已在本次切换中补齐为
  `ontology-v0.0.4`–`ontology-v0.0.8`，10 个版本现在都有独立版本文档。
- 2026-12-14 完成版本线重排（**最终口径**）：上一轮的 `0.2.0`–`0.3.6` 编号已作废，远端 tag
  已按最终编号改名完毕。最终分段为 `0.1.x`＝10 月及以前、`0.2.x`＝11 月、`0.3.0`＝11-28 收口、
  `0.3.1`–`0.3.6`＝12 月六个切点；`0.3.0` 现指向 `05624d7`。完整映射见下方
  「版本线重排（2026-12-14，最终口径）」。

| 版本 | 日期 | 状态 | 说明 |
| --- | --- | --- | --- |
| [ontology-v0.3.6](./ontology-v0.3.6.md) | 2026-12-14 | 正式版（当前版本） | 版本线校准：按最终编号重排发布线、校准当前版本标识与 tag 契约测试（当前 `master` 头部 `078e8b3`） |
| [ontology-v0.3.5](./ontology-v0.3.5.md) | 2026-12-11 | 正式版（历史版本） | 组件契约 1211：全局市场分析组件、卡片按更新后的交付分析契约对齐 |
| [ontology-v0.3.4](./ontology-v0.3.4.md) | 2026-12-11 | 正式版（历史版本） | 会话持久化：用户隔离 PG 会话与运行时状态、可分享助手 `/cockpit/assistant` 与嵌入式会话列表 |
| [ontology-v0.3.3](./ontology-v0.3.3.md) | 2026-12-11 | 正式版（历史版本） | 本体规则引擎：规则引擎页面、按术语规范的输出模板、附件与分析范围跨恢复保留 |
| [ontology-v0.3.2](./ontology-v0.3.2.md) | 2026-12-10 | 正式版（历史版本） | 驾驶舱组件化发布（按 card ID 识别与发布查询）+ Kaniko 依赖缓存 + 会话 PG 默认开关 |
| [ontology-v0.3.1](./ontology-v0.3.1.md) | 2026-12-08 | 正式版（历史版本） | 储小策 AgentKit 助手与工作台轮次/工具播报：8 次 `feature/chuxiaoce-agentkit-ui` 合入、驾驶舱助手、会话 PG 镜像、平台 Cypher 查询 |
| [ontology-v0.3.0](./ontology-v0.3.0.md) | 2026-11-28 | 正式版（历史版本，11-28 收口） | 工作台细节修复（问题条/卡片标题/删除图标、行切换、设置页本体平台列出来源、命中数当工具摘要、去掉嵌套图表框、本地与平台数据源可同时选）+ 本体平台目录与方言免环境变量发现（`fd2450f`） |
| [ontology-v0.2.5](./ontology-v0.2.5.md) | 2026-11-25 | 正式版（历史版本） | AgentKit 工作台：`/workbench` 切换、`/workbench-legacy` 恢复 demo2 构建、assistant-ui 运行时、结果/证据/本体子图、V6.1 交接与按轮历史恢复 |
| [ontology-v0.2.4](./ontology-v0.2.4.md) | 2026-11-12 | 正式版（历史版本） | 驾驶舱商机 V3 建议/证据、V2 加固、共同分析排版与数字高亮、Process360 客户 schema、客户镜像内置本体 |
| [ontology-v0.2.3](./ontology-v0.2.3.md) | 2026-11-10 | 正式版（历史版本） | Cockpit AI 卡片交付与 AP/DeepSeek 契约：有界取数、reasoning 回传、业务维度与风险—原因编号、证据 canvas、原型排版 |
| [ontology-v0.2.2](./ontology-v0.2.2.md) | 2026-11-09 | 正式版（历史版本） | 卡片优先刷新与分析诊断：按可见性分析、阶段独立发布、手动刷新重新排队、失败诊断脱敏持久化 |
| [ontology-v0.2.1](./ontology-v0.2.1.md) | 2026-11-09 | 正式版（历史版本） | 客户离线部署、冻结年度发布与默认排序：客户 DDL 本体工作簿、env-only 配置、冻结年度 AI 发布与静默控件 |
| [ontology-v0.2.0](./ontology-v0.2.0.md) | 2026-11-06 | 正式版（历史版本） | Workbench Pro UI 与 Cockpit 期间缓存：整页 Pro UI 迁移、会话轮次导航、本体命中图谱、按期间缓存与合并刷新 |
| [ontology-v0.1.10](./ontology-v0.1.10.md) | 2026-11-03 | 正式版（历史版本） | Workbench 本地 Excel 与只读 PostgreSQL：独立 `WORKBENCH_PG_*` 配置、实体/属性/关系映射、只读取数 |
| [ontology-v0.1.9](./ontology-v0.1.9.md) | 2026-11-02 | 正式版（历史版本） | 驾驶舱展示与任务下发收口：风险去重、客户覆盖数量、调查步骤与任务日历期限 |
| [ontology-v0.1.8](./ontology-v0.1.8.md) | 2026-11-02 | 正式版（历史版本） | 风险交付与评测体系：驾驶舱业务黄金评测、风险事实与原因分离、整改草稿与可选实验引擎 |
| [ontology-v0.1.7](./ontology-v0.1.7.md) | 2026-10-30 | 正式版（历史版本） | 部署收敛与分析可信性修复：每环境一个分析容器、收紧分析交付边界、修复风险标签与订单筛选 |
| [ontology-v0.1.6](./ontology-v0.1.6.md) | 2026-10-30 | 正式版（历史版本） | Process360 闭环与驾驶舱分析运行时：五场景取证、可信草稿、全 AI 插槽独立发布与静默刷新 |
| [ontology-v0.1.5](./ontology-v0.1.5.md) | 2026-10-27 | 正式版（历史版本） | Cockpit 加载性能 PATCH：整页缓存与后台更新、AP 短时复用与 individual 拆批、生产版 Vue、gzip/内容哈希静态资源、AI 插槽按页加载与初始化并行化 |
| [ontology-v0.1.4](./ontology-v0.1.4.md) | 2026-10-26 | 正式版（历史版本） | V3 经营驾驶舱 POC：三个独立看板路由、交付 ProUI 元数据、三节点穿透式分析、真实模型分析插槽与 mock 对齐的风险卡片 |
| [ontology-v0.1.3](./ontology-v0.1.3.md) | 2026-10-20 | 正式版（历史版本） | 主服务内置远程 MCP、Fuxi 零本地凭据接入、16 个受控分析工具、`CanvasGenerate` Artifact URL 交付、demo2 代理与语义检索快路径修复 |
| [ontology-v0.1.2](./ontology-v0.1.2.md) | 2026-10-15 | 正式版（历史版本） | 分析逻辑剥离包收尾（真实工具运行时、`CanvasGenerate` 整页交付）、多步分析中文过程播报、取数证据与双环境对比归档、`20260727` 归档改「临时分支 → `master`」 |
| [ontology-v0.1.1](./ontology-v0.1.1.md) | 2026-10-08 | 正式版（历史版本） | 分析逻辑剥离包 `ontology-analytics-skill`：路由 → L1–L5 SOP → 五道闸门、真实工具运行时 `tools/`（17 个真实工具、凭据外置） |
| [ontology-v0.1.0](./ontology-v0.1.0.md) | 2026-09-29 | 正式版（历史版本） | PDT 数据湖切换 PG 引擎端到端修复、本体/MAL 与元数据契约迁移、会话回收站与匿名读取面收敛、X360 流程定义集成，`ontology-v0.0.x` → `ontology-v0.1.0` MINOR 收口 |
| [ontology-v0.0.10](./ontology-v0.0.10.md) | 2026-09-17 | 正式版（历史版本） | 分析 Agent 黄金评测集扩展到 482 条并新增 recorded-provider 回放层、GitLab CI/CD 接入项目 runner、产品版本号统一升级 |
| [ontology-v0.0.9](./ontology-v0.0.9.md) | 2026-09-17 | 正式版（历史版本） | 部署与运行配置固化、`.env` 增量同步契约、字面 IP 与周 changelog 规则（由误发的 `v0.2.0` 更正而来） |
| [ontology-v0.0.8](./ontology-v0.0.8.md) | 2026-09-08 | 正式版（历史版本） | 可配置应用 Base Path；发布主线收口到 `master`，changelog 收敛为按周维护 |
| [ontology-v0.0.7](./ontology-v0.0.7.md) | 2026-09-07 | 正式版（历史版本） | 轻量结构化 cognitive policy 决策记录（`cognitive_policy` SSE 快照） |
| [ontology-v0.0.6](./ontology-v0.0.6.md) | 2026-09-07 | 正式版（历史版本） | 多实例共享并发协调与 fencing 租约（可选 Redis，默认 local 行为不变） |
| [ontology-v0.0.5](./ontology-v0.0.5.md) | 2026-09-07 | 正式版（历史版本） | 轻量 Recovery 状态机与 checkpoint、可重试恢复 |
| [ontology-v0.0.4](./ontology-v0.0.4.md) | 2026-09-07 | 正式版（历史版本） | Tool Runtime 执行边界：执行标识、超时、幂等与 stale-result 拒绝 |
| [ontology-v0.0.3](./ontology-v0.0.3.md) | 2026-09-03 | 正式版（历史版本） | 本体子图语义环形可视化与布局控件体验收敛（自定义选择器、键盘闭环、option 悬浮说明） |
| [ontology-v0.0.2](./ontology-v0.0.2.md) | 2026-09-02 | 正式版（历史版本） | 可靠性硬化、共享本体图包接入、GitLab 交付与容器化端口规范 |
| [ontology-v0.0.1](./ontology-v0.0.1.md) | 2026-08-28 | 正式版（历史版本） | eimosp-ontology-agentic-analytics 智能分析首个完整可用版本 |

## 版本线重排（2026-12-14，最终口径）

2026-12-14 按用户一次性授权重排版本线。**远端 tag 已按最终编号改名完毕**，上一轮的
`0.2.0`–`0.3.6` 编号已作废；本文档、版本规范与版本载体统一按最终编号表述。
最终分段：`0.1.x`＝10 月及以前、`0.2.x`＝11 月、`0.3.0`＝11-28（`05624d7`）收口、
`0.3.1`–`0.3.6`＝12 月六个切点；tag 指向的定版 commit 不变。

| 作废编号（master 旧编号） | 最终编号 | 定版提交 | 日期 |
| --- | --- | --- | --- |
| ontology-v0.2.0 | ontology-v0.1.1 | `c82221fb` | 2026-10-08 |
| ontology-v0.2.1 | ontology-v0.1.2 | `3c4de1e7` | 2026-10-15 |
| ontology-v0.2.2 | ontology-v0.1.3 | `a805a66e` | 2026-10-20 |
| ontology-v0.2.3 | ontology-v0.1.4 | `3287c911` | 2026-10-26 |
| ontology-v0.2.4 | ontology-v0.1.5 | `80e0c5ea` | 2026-10-27 |
| ontology-v0.2.5 | ontology-v0.1.6 | `3b1bc1e6` | 2026-10-30 |
| ontology-v0.2.6 | ontology-v0.1.7 | `4c63e4d3` | 2026-10-30 |
| ontology-v0.2.7 | ontology-v0.1.8 | `8f673fc5` | 2026-11-02 |
| ontology-v0.2.8 | ontology-v0.1.9 | `c5ce1392` | 2026-11-02 |
| ontology-v0.2.9 | ontology-v0.1.10 | `179a0cf7` | 2026-11-03 |
| ontology-v0.3.0 | ontology-v0.2.0 | `5f2a615c` | 2026-11-06 |
| ontology-v0.3.1 | ontology-v0.2.1 | `6f051934` | 2026-11-09 |
| ontology-v0.3.2 | ontology-v0.2.2 | `f887aad8` | 2026-11-09 |
| ontology-v0.3.3 | ontology-v0.2.3 | `7c586b29` | 2026-11-10 |
| ontology-v0.3.4 | ontology-v0.2.4 | `ce405db4` | 2026-11-12 |
| ontology-v0.3.5 | ontology-v0.2.5 | `2fd51cc6` | 2026-11-25 |
| ontology-v0.3.6 | ontology-v0.3.0 | `05624d7d` | 2026-11-28 |

12 月新增六个切点（由发布任务建 tag，本仓库改动只补文档）：

| 最终编号 | 定版提交 | 日期 | 能力包 |
| --- | --- | --- | --- |
| ontology-v0.3.1 | `f5252e8` | 2026-12-08 | 储小策 AgentKit UI 系列（8 次 `feature/chuxiaoce-agentkit-ui` 合入） |
| ontology-v0.3.2 | `2bc30b0` | 2026-12-10 | 驾驶舱组件化发布（`feature/cockpit-component-publications` 三次合入）+ Kaniko 依赖缓存 + 会话 PG 默认开关 |
| ontology-v0.3.3 | `9887929` | 2026-12-11 | 本体规则引擎（`feature/rule-engine`） |
| ontology-v0.3.4 | `6b56752` | 2026-12-11 | 会话持久化（`feature/cockpit-session-postgres`：用户隔离 PG 会话与运行时状态） |
| ontology-v0.3.5 | `0deb56a` | 2026-12-11 | 组件契约 1211（`feature/cockpit-component-contract-1211`：全局市场分析组件、卡片契约对齐） |
| ontology-v0.3.6 | `078e8b3` | 2026-12-14 | 版本线校准（当前 `master` 头部） |

映射规则：

1. 1:1 机械改名，严格按上表；tag 指向表中登记的同一 commit，不改任何历史提交。
2. 替换按版本号长度倒序执行（先 `0.3.6`、再 `0.3.5`……最后 `0.2.0`），用占位符避免
   `0.3.0`→`0.2.0`→`0.1.1` 串链误替换。
3. 同时处理 `ontology-vX.Y.Z`、`vX.Y.Z`、裸 `X.Y.Z` 三种写法（裸号只出现在
   `pyproject.toml` 与前端清单）。
4. `ontology-v0.0.1`–`ontology-v0.0.10` 与 `ontology-v0.1.0` 保持不变。
5. 重排只改显示版本号，不改原版本的变更性质判定（原文写的 PATCH/MINOR 仍以原文为准）；
   `0.1.x` / `0.2.x` / `0.3.x` 分段用于对齐月度节奏，不表示每个版本都是 MINOR。
6. 历史 changelog、`docs/specs/` 与 `API/` 中的旧名属于历史记录，不回写。
7. tag、GitLab Release 与部署由上层统一执行；本次仓库改动不创建/删除 tag、不建 Release、
   不建 MR，也不 push `master`。

## 2026-11-03 历史补发

本次新增五个历史 tag 与 Release，不改写原有版本；历史合入日期与实际补发日期分开记录。源码版本标识另由收口分支更新，不改写历史提交。下表版本号按最终编号书写（当时编号为 `0.2.5`–`0.2.9`）。

| 版本 | 历史合入日期 | 定版提交 | 主题 |
| --- | --- | --- | --- |
| [0.1.6](./ontology-v0.1.6.md) | 2026-10-30 | `3b1bc1e` | Process360 闭环与驾驶舱分析运行时 |
| [0.1.7](./ontology-v0.1.7.md) | 2026-10-30 | `4c63e4d` | 部署收敛与分析可信性修复 |
| [0.1.8](./ontology-v0.1.8.md) | 2026-11-02 | `8f673fc` | 风险交付与评测体系 |
| [0.1.9](./ontology-v0.1.9.md) | 2026-11-02 | `c5ce139` | 驾驶舱展示与任务下发收口 |
| [0.1.10](./ontology-v0.1.10.md) | 2026-11-03 | `179a0cf` | Workbench 本地 Excel 与只读 PostgreSQL |

该批次完成后合计 21 个正式 tag 与 Release（按当时编号统计）。

## 2026-11-10 版本补发

按 master 已合入的定版点补发版本，tag 指向对应 master 合并提交；不改写历史提交。下表版本号按最终编号书写（当时编号为 `0.3.0`–`0.3.4`）。

| 版本 | 历史合入日期 | 定版提交 | 主题 |
| --- | --- | --- | --- |
| [0.2.0](./ontology-v0.2.0.md) | 2026-11-06 | `5f2a615` | Workbench Pro UI 与 Cockpit 期间缓存 |
| [0.2.1](./ontology-v0.2.1.md) | 2026-11-09 | `6f05193` | 客户离线部署、冻结年度发布与默认排序 |
| [0.2.2](./ontology-v0.2.2.md) | 2026-11-09 | `f887aad` | 卡片优先刷新与分析诊断 |
| [0.2.3](./ontology-v0.2.3.md) | 2026-11-10 | `7c586b2` | AI 卡片交付与 AP/DeepSeek 契约 |
| [0.2.4](./ontology-v0.2.4.md) | 2026-11-12 | `ce405db` | 驾驶舱商机 V3/V2 与 Process360、客户镜像适配 |

## 下一个 MINOR 计划

- 占位：按月度节奏规则 R1/R2，由用户在下一次月度收口时明确指定 MINOR 版本号（预期 `ontology-v0.4.0`）与 target commit；未指定前不得自行创建 MINOR、PATCH 或 tag。
- 新的 `ontology-vX.Y.0` 必须同时建立独立 `release/ontology-vX.Y.0` 分支（R10）。

当前正式版本：ontology-v0.3.6（正式版 / 当前版本）；合计 34 个正式 tag 与 Release（0.0.1–0.0.10 共 10 个、0.1.0、0.1.1–0.1.10 共 10 个、0.2.0–0.2.5 共 6 个、0.3.0–0.3.6 共 7 个）。
