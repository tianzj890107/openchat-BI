# 智能分析 ontology-v0.1.15

## 基本信息

- 版本：`ontology-v0.1.15`
- 定版日期：`2026-11-25`
- 状态：正式版 / 历史版本
- 版本位次：**PATCH**（`ontology-v0.1.14` → `ontology-v0.1.15`），用户明确授权发布
- 定版提交：`ce405db422246c3892551a1a1aa1364d8d9f3801`（`master` 头部）
- Git Tag：`ontology-v0.1.15`（annotated）
- GitLab Release：[智能分析 ontology-v0.1.15](https://gitlab.boulderaitech.com/ai-team/eimosp-ontology-agentic-analytics/-/releases/ontology-v0.1.15)

## 版本概览

`ontology-v0.1.15` 是 `master` 上尚未发版的驾驶舱与数据适配 PATCH，覆盖 `ontology-v0.1.14` 定版之后合入的驾驶舱/商机、Process360 与客户交付改动。

## 主要变化

- 驾驶舱商机 V3：采纳建议与证据规则，支持契约风险与风险关联动作，证据计数暴露给风险卡模板，建议负责人样式与待办后缀收敛。
- 商机 V2 加固：由本体规则驱动、AP 回退；模型参与风险判断；证据交付与聚合回退加固；已有文案校验不覆盖；进度与已确认签约隔离。
- 共同分析展示：按原型排版并对齐调色板 token、高亮数字，去除风险概览元数据块。
- Process360：固定查询适配客户物理 schema。
- 客户交付：镜像内置已验证本体。

## 验证

- 已核对 `ontology-v0.1.14..ce405db` 的 18 个提交范围，与版本索引补发记录一致。
- 本次为补发式定版：tag 指向既有 `master` 头部，未重跑该历史范围的业务全量测试，不宣称历史缺口已关闭。

## 边界

- 不含 AgentKit 工作台（`/workbench` 切换、`/workbench-legacy` 恢复）等临时分支提交，这些内容进入 `ontology-v0.1.16`。
- 补发式定版：tag 树内 `APP_VERSION` 仍为上一版本显示值；版本文档与版本号提交位于后续 `ontology-v0.1.16` 提交中，不在本 tag 内（与 `ontology-v0.1.11`–`ontology-v0.1.14` 的补发方式一致）。
- 本次发布不触发部署，不创建 release 分支，不修改已有 tag 或 Release。

## 相关记录

- 上一版本：[ontology-v0.1.14](./ontology-v0.1.14.md)
- 下一版本：[ontology-v0.1.16](./ontology-v0.1.16.md)
- 版本规范：[语义化版本与正式发布规范](./versioning-policy.md)
