# 智能分析 ontology-v0.3.2

## 基本信息

- 版本：`ontology-v0.3.2`
- 定版日期：`2026-12-10`
- 状态：已定版；tag 与 Release 由发布任务创建
- 版本位次：**PATCH**（`ontology-v0.3.1` → `ontology-v0.3.2`）
- 定版提交：`2bc30b0`（`master` 合并提交，2026-12-10）
- Git Tag：`ontology-v0.3.2`（由发布任务创建，本仓库改动不创建 tag）
- GitLab Release：`ontology-v0.3.2`（由发布任务创建，本仓库改动不建 Release）
- 上一版本：[ontology-v0.3.1](./ontology-v0.3.1.md)
- 下一版本：[ontology-v0.3.3](./ontology-v0.3.3.md)

## 版本概述

`ontology-v0.3.2` 是驾驶舱组件化发布、构建缓存与会话 PostgreSQL 默认开关 PATCH，
承接 `ontology-v0.3.1`。区间为 `f5252e8..2bc30b0`（2026-12-10），共 29 个提交，
包含 3 次 `feature/cockpit-component-publications` 合入（`d1b43d5`、`034457c`、`24a156a`）、
`bugfix/kaniko-dependency-cache`（`3e07746`）与
`bugfix/conversation-pg-opt-in-default`（`2bc30b0`）。

## 用户可见变化

- 组件化发布：已发布卡片按 card ID 识别，与页面摆放位置解耦；发布查询必须携带 card ID；
  已发布的 AI 组件结果改为从会话 PostgreSQL 读取，卡片刷新不再依赖页面占位。
- 卡片查询：统一卡片查询的业务编码，空结果按 200 成功码处理（保留看板期望的成功码）；
  接受 org-id 视角与空过滤，并映射时间维度；保全数字字面量、发布货币计划偏差序列，
  同步 12 月原型数据。
- 契约与夹具：按组件契约文档生成原型夹具（只读契约文档，不改写），响应按 section 配对并
  标记契约缺陷；为 PDT 卡片查询登记网关地址。
- 会话持久化：用单一 opt-in 开关启用内置 PostgreSQL；报告附件与分析上下文随会话进入 PostgreSQL。
- 构建：Kaniko 缓存锁定的 Python 依赖，新增依赖基础镜像，默认使用 SWR Python 基础镜像，
  使普通 `docker build` 也可直接构建。

## 兼容性

- 向下兼容：卡片数据与组件订阅契约保持可读，旧页面摆放字段以注释形式保留；会话 PG 未开启时
  回退原有存储行为。
- 行为收紧：组件发布查询要求 card ID，缺少 card ID 的旧查询路径不再被接受。
- 版本入口统一为 `ontology-v0.3.2`；该切点提交的包管理清单版本标识保留重排前的源码标识
  （`0.1.16`），不随切点改写；源码标识在版本线校准提交 `078e8b3` 统一推进到 `0.3.6`。

## 验证

- 已核对 `f5252e8..2bc30b0` 共 29 个提交与 5 个合并点（3 组件化发布 + 1 构建缓存 + 1 会话开关）。
- 卡片发布/查询、原型夹具、Kaniko 构建与会话 PG 开关均有对应测试；未重跑全量业务评测。

## 已知限制

- 本版本**未部署**：tag/Release 与源码版本入口都不改变服务器上正在运行的服务。
- Tag `ontology-v0.3.2` 由发布任务创建并指向 `2bc30b0`；后写的本文档不在该 tag 中。
- 不包含 `2bc30b0` 之后的改动；规则引擎进入 `0.3.3`。
