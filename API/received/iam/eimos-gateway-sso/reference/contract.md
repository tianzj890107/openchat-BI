# eimos Gateway SSO — 行为契约

**版本**：2.0（对齐 `eimosp-foundation-web` 的 Cookie / `sessionValid` 模型）  
**受众**：任意前端（React、Vue 等）  
**SSOT**：本文。实现细节可不同，行为不得偏离。

## 1. URL 模型

```text
{domain}/api/gateway2/{servicePath}
```

| 部分 | 含义 | 示例 |
|------|------|------|
| `{domain}` | 环境主机 | `https://cdt-dev.eimos.com` 或 `http://local.cdt-dev.eimos.com:9530` |
| `/api/gateway2` | 固定网关前缀 | 下列 API 均需带此前缀 |
| `{servicePath}` | 在后台 API 控制台、挂在该应用下的路径 | `iam/sysAndUser/info` |

`servicePath` **不含**前导 `/api/gateway2`。文档中建议 **不要** 以斜杠开头（`iam/...`、`gw-bff/...`）。

### 绝对回跳 URL（登录 `redirect` 与登出 `continue`）

一律：

```text
{window.location.origin}{basename}{path}{search}{hash}
```

| 规则 | 说明 |
|------|------|
| Origin | 当前页 `window.location.origin`（含本地 subdomain） |
| Basename | 应用挂载路径，如 `/foundation`、`/deck` |
| Path | 应用内路径，勿重复拼接 basename |
| 用途 | 登录的 `redirect`；注入登出链路的 `continue` |

当前标准下，gateway 登录/登出 **不要** 只用相对回跳 URL。

## 2. 请求头

| Header | 必填 | 取值 |
|--------|------|------|
| `X-App-Id` | 是（所有 gateway2 XHR/fetch） | 应用控制台发放的 App id（由人工提供） |
| `Cookie` | 是（浏览器） | 登录后的 SSO 会话 Cookie（`withCredentials` / `credentials: 'include'`） |
| `Authorization` | 可选 | 仅开发 URL token；非 Cookie SSO 主路径 |

缺少 / 错误的 `X-App-Id` → 常见 **401** 或 **4003**。

## 3. APIs

### 3.1 SSO 登录（Document 整页跳转 — 非 XHR）

```http
GET {authBase}/gw-bff/api/auth/login?redirect={encodeURIComponent(absoluteReturnUrl)}
```

- `authBase` = `{domain}/api/gateway2`
- 浏览器跟随 302 OAuth 链；IdP 种 Cookie；落到 `redirect`

### 3.2 登出

```http
POST {authBase}/gw-bff/api/auth/logout
```

响应（若有 gateway 信封解包后的业务数据）：

```ts
interface GatewayLogoutResponse {
  logoutUrl: string;
  message: string;
}
```

**客户端必须**：

1. 清理本地鉴权状态。
2. 若 `logoutUrl` 非空：
   - 按 URL 解析。
   - 读取 query `post_logout_redirect_uri`。
   - 若存在：解析该 URI，设置 search 参数 `continue` = 绝对回跳 URL，写回 `post_logout_redirect_uri`，再 `location.replace` 最终 `logoutUrl`。
   - 若不存在：直接跳转 `logoutUrl`。
3. 若缺少 `logoutUrl` 或请求失败：带着绝对回跳 URL 跳转 SSO 登录。

### 3.3 当前用户

```http
GET {authBase}/iam/sysAndUser/info
X-App-Id: {appId}
Cookie: (session)
```

归一化为：

```ts
interface UserInfo {
  userId: string;
  userName: string;
  userAccount?: string;
  tenantId?: string;
  roles: string[];
  buttons: string[];
  homePage?: string;
}
```

将嵌套 IAM 结构（如 `data.userInfo.user` 等）映射到此模型。业务身份维度优先用 `userAccount`。

### 3.4 用户分页（可选 — 选择器）

```http
POST {authBase}/iam/user/v2/page2
Content-Type: application/json
```

常见 body 字段：`pageNum`、`pageSize`、`userName`、`userAccount`、`deptId`、`postId`、`postIdList`、`phoneNumber`、`status`。

选择器 option 的 `value` 优先用 `userAccount`。

**已废弃 — 禁止调用**：`GET /system/user/list` 或任何对其的回退。

## 4. Info 决策表

同时评估 **HTTP status** 与 **body `code`**（code 按字符串比较）。

| 条件 | failureKind / 结果 | 客户端行为 |
|------|-------------------|------------|
| body `code` ∈ 成功码（如环境配置的 `0` / `200`） | success | 持久化 UserInfo；`sessionValid = true` |
| HTTP 401 **或** body `code === '401'` | `unauthorized` | 清理 / 会话无效；路由 → SSO |
| body `code === '500'` | **资料降级** | **保持会话**；`sessionValid = true`；可提示用户；有则用 body 中的 UserInfo，否则用缓存 |
| body `code === '4003'` **或** `'403003'` | `api_not_registered` | **禁止 SSO**；展示注册提示；视为硬配置错误（如 HTTP 503 页） |
| 其他错误 | `unknown` | bootstrap 失败；勿标 auth-ready；避免 SSO 死循环 |

说明：

- 降级 **500** 表示 gateway 会话可能仍有效，但 IAM 资料拉取失败 — **不是**登出。
- 成功码集合由项目配置；比较时按字符串。

## 5. 会话模型

| 概念 | 规范 |
|------|------|
| 真实会话 | 共享域上的 HttpOnly（或 gateway）Cookie — 如 `gw_session` |
| 前端登录标记 | `sessionValid \|\| Boolean(userInfo.userId)` |
| localStorage JWT | 非 Cookie 模式的真相源 |
| 占位 token `gateway-cookie-session` | **已废弃**；新接入不要再要求 |

可选：首次 info 前短暂等待可读会话 Cookie（慢设备上的 SSO 竞态）。

## 6. 守卫与 401

| 事件 | 行为 |
|------|------|
| 进入受保护路由且未登录 | 整页 replace → 登录 URL，带绝对 `redirect` |
| XHR/fetch HTTP 401 或配置的业务登出码 | 同样 SSO 跳转，回跳为当前绝对地址 |
| info `api_not_registered` | 不跳 SSO |

## 7. 范围外

- 实现 IdP / OAuth 服务端
- 非 gateway2 遗留栈（除非另有 PRD）
- MFA / 微信绑定等扩展
- 将 `refreshToken` 重试作为 Cookie SSO 主恢复手段

## 8. 兼容说明

旧文档可能提到 `localStorage` 占位 token，或生产用相对 `redirect`。**当前契约**要求绝对回跳 URL，以及上文的 sessionValid / 资料模型。
