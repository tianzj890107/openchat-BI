# Workbench 用户账号对接

2026-12-14 · 适用于宿主平台前端、网关与 Agent 联调。建模入口需先应用 Ontology Agent 的同版改动。路径以各环境部署的挂载前缀为准。

## 宿主前端

从当前登录用户资料读取 `userAccount`，以十进制数字字符串传递，保留前导零。不要改用用户 ID、姓名、本体库 ID 或驾驶舱视角 ID。无需新增登录页。切换登录用户时重新打开页面或重建 iframe，不复用上一个用户的会话指针。

| 跳转目标 | 示例链接 |
| --- | --- |
| 智能建模 | `/api/ontology-agent/modeling/?userAccount=364` |
| 智能分析 Workbench | `/api/ontology-agentic-analytics/workbench?userAccount=364` |
| Cockpit 独立助手 | `/api/ontology-agentic-analytics/cockpit/assistant?userAccount=364` |
| Cockpit 嵌入对话 | `/api/ontology-agentic-analytics/cockpit/assistant/sessions?userAccount=364` |
| Cockpit 总览 | `/api/ontology-agentic-analytics/cockpit/overview?id=1&userAccount=364` |

示例中的 364 只用于说明。使用已有目标地址，可保留任务、本体库、页面与筛选参数。

```js
function agentLink(existingUrl, currentUser) {
  const value = String(currentUser.userAccount ?? "");
  if (!/^[0-9]+$/.test(value)) throw new Error("没有可用的登录账号");
  const url = new URL(existingUrl, location.origin);
  url.searchParams.set("userAccount", value);
  return url.href;
}
```

仅对配置好的 Agent 地址使用此函数。链接不附带 Token、Cookie 或网关密钥。挂载页内的同源 API fetch 将数字账号转成请求头。直接调用接口的前端需在每个请求上设置 `X-User-Account`，含列表、切换本体库、对话、续聊、选择、子图、上传和手动分析。流式调用用带头的 fetch，原生 EventSource 或普通导航由网关补头。API 不从查询串或 JSON 里读账号。

## 网关与服务端

- 数字账号是 MAL 的权限参数，浏览器可修改。正式入口须从已认证会话核对或覆盖账号，拒绝账号不一致的请求，限制客户端直连后端。网关直接注入该头时，页面可省略链接参数。
- 配置 `MAL_ACCOUNT_GATEWAY_SECRET` 时，由网关清除客户端同名头，在确认身份后通过 `X-MAL-Gateway-Key` 传入服务端共享凭据。缺少或错误的凭据会导致带账号的请求返回 401。未配置时由可信上游保证账号真实性。此机制不代替账号与登录态的核对。
- Cockpit 对话、历史列表、详情、保存、归档、澄清、子图和深度分析交接均使用同一个 `X-User-Account`。前端无需提供 `X-User-Id`、`X-Tenant-Id` 或 `X-Cockpit-Identity-Key`。旧用户头和旧专用密钥不能代替账号或改变归属。服务端保留租户隔离，详见[会话与旧历史配置](../../docs/specs/cockpit-session-postgres.md)。
- 建模登录态、应用标识和本体库标识沿用原约定。Cockpit 助手的 `/api/analysis360/*` 即使本地未配置远端也需要当前账号，缺失、非数字或重复均返回 400。
- 对远端工作台请求，缺失、非数字或重复账号应返回 400。交互请求不借用后台账号。手动年度卡片刷新遇到其他账号正在执行时返回 409。
- 本次覆盖实际 HTTP 取数和工作台运行态隔离。直连 PostgreSQL、离线文件、已有快照和历史持久化需要各自的权限控制。夜间发布作业只处理已有快照，取数端需独立传递账号。Cockpit 的后台调度、预热和启动时的本体库目录读取使用服务端后台账号（`MAL_BACKGROUND_ACCOUNT`，未配置时默认夜间账号 `395`），不用于缺账号的交互请求。

## 联调验收

1. 用两个不同账号分别打开同一链接，检查同源 API 请求头与登录用户一致。保留已有业务参数。
2. 使用两个授权范围不同的账号查询同一个库，核对 MAL 收到的账号和实际结果。确认一个用户的流式对话与缓存不会被另一个复用。
3. 改动浏览器里的账号参数，确认网关拒绝请求或按已登录账号重写。缺失或非法账号不能回退到任务执行人。
4. 直接打开助手、嵌入对话、总览侧栏分别验证新会话与历史续聊。分别以两个账号使用同一个会话 ID，确认互不可见，交接 ID 也不能跨账号预览或消费。
