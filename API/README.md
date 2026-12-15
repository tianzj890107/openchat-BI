# Analytics API 目录

按接口由谁实现、谁调用归档。先查 [两仓权限接入清单](internal/iam-integration.md) 和 [Analytics 路由表](internal/analytics-routes.md) 确认入口范围。路由表记录当前代码，网关注册情况需另行核对。

## provided · Analytics 提供给前端或其他系统

| 契约 | 调用方与用途 |
| --- | --- |
| [Workbench 用户账号对接](provided/mal-user-account.md) | 建模、分析、Cockpit 跳转参数和接口请求头 |
| [智能分析 Agent 前端 API](provided/智能分析Agent前端API.md) | 工作台对话、会话、报告与数据源 |
| [Cockpit AI 卡片读取](provided/cockpit-component-results.md) | 驾驶舱组件查询，附 [完整联调样例](provided/fixtures/cockpit-component-prototype.json) |

变更已发布的 URL、认证方式、字段或 SSE 行为时，需要和实际调用方核对兼容性。移动文档不改变现有接口地址。

## received · 其他系统提供的接口和原件

| 来源 | 文档 |
| --- | --- |
| 权限中心 | [开发配置指南](received/iam/权限开发配置指南.md) · [Gateway SSO PDF](<received/iam/权限中心eimos Gateway SSO.pdf>) · [接入目录](received/iam/eimos-gateway-sso/SKILL.md) · [行为契约](received/iam/eimos-gateway-sso/reference/contract.md) · [前置条件](received/iam/eimos-gateway-sso/reference/prerequisites.md) · [验收表](received/iam/eimos-gateway-sso/reference/acceptance.md) · [原件清单](received/iam/MANIFEST.md) |
| 本体平台 | [MAL](received/ontology/本体MAL层API.md) · [元数据查询](received/ontology/本体元数据查询API-WIP.md) · [指标维度计算](received/ontology/指标维度计算API-WIP.md) · [实例计算](received/ontology/本体实例计算API-WIP.md) · [常用 API](received/ontology/常用API.docx) · [图库](received/ontology/图库常用语句.md) · [加密参考](received/ontology/ConnectionConfigCrypto.java) · [原件清单](received/ontology/MANIFEST.md) |
| X360 | [流程定义查询](received/x360/X360提供给AI的接口.md) · [原件清单](received/x360/MANIFEST.md) |
| Fuxi | [风险待办来源推送](received/fuxi/risk-todo-source-api.md) · [原件清单](received/fuxi/MANIFEST.md) |

每个来源的 `MANIFEST.md` 登记原件及子目录的 SHA-256。保留收到的字节和目录结构，不自动格式化。自行整理的上游说明放在对应来源的 `notes/` 下，例如 [本体只读查询适配](received/ontology/notes/ontology-agent-api-integration.md)。本地输入《AI组件出入参定义》保留原位置，仅用于生成器校验。

## internal · 内部维护

- [系统接口调用与代码统计](internal/系统接口调用与代码统计.md) 记录历史接入情况。
- [两仓权限接入清单](internal/iam-integration.md) 区分登录、功能点、服务调用和数据归属。
- [Analytics 路由表](internal/analytics-routes.md) 按方法和路径逐项核对，包含可选入口。

原件和路由检查可在仓库根目录运行 `python -m unittest discover -s tests -p 'test_api_inventory.py'`。
