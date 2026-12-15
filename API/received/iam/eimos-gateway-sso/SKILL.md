---
name: eimos-gateway-sso
description: >-
  将 eimos gateway2 Cookie SSO（gw-bff 登录/登出、IAM info、X-App-Id、redirect/continue
  绝对地址、info body code 500 降级会话、4003 禁止 SSO 死循环）接入任意前端技术栈。
  在涉及接入权限中心、gateway SSO、/api/gateway2、gw-bff、iam/sysAndUser/info、
  logout continue、X-App-Id，或用 Cookie 会话替换 SPA 表单登录时使用。
---

# eimos Gateway SSO 接入

与框架无关的接入手册。**行为 SSOT** = [reference/contract.md](reference/contract.md)。  
参考实现 = `eimosp-foundation-web`（见 [examples/foundation-react.md](examples/foundation-react.md)）。  
**不要**把 React 目录树当成硬性要求；按目标技术栈实现等价行为即可。

## 何时使用

- 新建或已有 SPA 需接入 eimos **gateway2 + Cookie SSO**
- 用户提到：接入权限中心 / SSO / gateway2 / gw-bff / IAM info / logout continue
- 从 SPA 表单登录 + localStorage JWT 迁移到 Cookie 会话

## 硬性规则

1. **前置条件缺失则停止** — 不得编造 `X-App-Id`，也不得代为在控制台注册 API。见 [reference/prerequisites.md](reference/prerequisites.md)。
2. **契约优先于照抄** — 对齐 [reference/contract.md](reference/contract.md)；foundation 仅为示例映射。
3. **真实/gateway 模式下，不以 SPA `/login` 为主入口**。
4. **不以 `refreshToken` 作为 Cookie SSO 主路径** — 401 → 整页跳转 SSO。
5. **info 的 body `4003` / `403003`** → **禁止**跳转 SSO（会死循环）。
6. **info 的 body `500`** → 会话仍有效（资料降级）；**禁止**当成登出。
7. **登录 `redirect` 与登出 `continue`** → 必须是绝对地址：`{window.location.origin}{basename}{path}`（保留 query/hash）。
8. **不要**把占位 token `gateway-cookie-session` 当作登录真相源（已废弃）。优先使用 session-valid 标记 + Cookie + info 得到的用户资料。

## 工作流

复制并跟踪：

```text
SSO 接入进度:
- [ ] 0. 阅读 contract.md
- [ ] 1. 前置条件门禁（prerequisites.md）
- [ ] 2. HTTP 客户端（gateway base + credentials + X-App-Id）
- [ ] 3. API 封装（登录跳转、登出、info [, page2]）
- [ ] 4. 会话引导（bootstrap）+ 失败分类
- [ ] 5. 路由守卫 / 应用入口
- [ ] 6. 登出 + continue 注入 + 可选 /login-out
- [ ] 7. 401 / logoutCodes → SSO
- [ ] 8. 验收（acceptance.md）
```

### 0. 加载 SSOT

写代码前先读 [reference/contract.md](reference/contract.md)。

### 1. 前置条件门禁

按 [reference/prerequisites.md](reference/prerequisites.md) 执行。

若缺少 `X-App-Id`、gateway2 确认，或已注册的 `servicePath` 列表：

- **停止写代码**
- 向人工负责人输出 **§ 前置条件缺失** 清单
- Agent 不得自行登录应用管理 / 后台 API 控制台

### 2. HTTP 客户端

| 要求 | 规范 |
|------|------|
| Auth/IAM base | `{domain}/api/gateway2`（每次请求都带此前缀） |
| Credentials | Auth/IAM 客户端使用 `withCredentials: true`（或 fetch `credentials: 'include'`） |
| Header | 所有 gateway2 请求带 `X-App-Id: {人工提供的值}` |
| 分离 | base 不同时，优先拆分 auth 客户端与业务客户端；需要时两者都必须走 gateway2 |

### 3. API 面

只按契约 § APIs 实现：

| 能力 | Method | servicePath |
|------|--------|-------------|
| SSO 登录 | GET（整页 Document 跳转） | `gw-bff/api/auth/login?redirect={absoluteUrl}` |
| 登出 | POST | `gw-bff/api/auth/logout` → body `logoutUrl` |
| 当前用户 | GET | `iam/sysAndUser/info` |
| 用户选择（可选） | POST | `iam/user/v2/page2` |

完整 URL = `{domain}/api/gateway2/{servicePath}`。

### 4. 会话引导（bootstrap）

应用启动 / auth-ready 门禁时：

1. （可选）从 URL query 水合 token（`token` / `access_token`），**仅开发用**；生产勿依赖。
2. 带 Cookie 调用 `GET iam/sysAndUser/info`。
3. 按契约 **info 决策表** 映射响应。
4. 成功或 **降级（500）**：标记会话有效；持久化归一化后的 `UserInfo`。
5. `unauthorized`：会话无效 → 守卫将跳转 SSO。
6. `api_not_registered`（4003/403003）：展示明确错误；**永不**跳转 SSO。

登录判定（概念）：`sessionValid || Boolean(userInfo.userId)`。

### 5. 路由守卫

- 未登录访问受保护路由 → `window.location.replace` 到 gateway 登录，`redirect` = 绝对回跳 URL（含应用 basename）。
- 常量/公开路由跳过 SSO。
- SSO 回跳后再次 bootstrap，再注入鉴权路由 / 渲染应用。

### 6. 登出

1. 清理本地鉴权状态（storage、内存会话、必要缓存等）。
2. `POST gw-bff/api/auth/logout`。
3. 若有 `logoutUrl`：
   - 构造 `continueUrl` = 绝对回跳 URL（与登录 `redirect` 同一 helper）。
   - 解析 `logoutUrl`；读取 `post_logout_redirect_uri`；在该 URI 上设置 `continue={continueUrl}`；写回后跳转。
4. 否则 / 失败 → 跳转 gateway 登录。

可选空白路由（如 `/login-out`）：清会话；尊重 `post_logout_redirect_uri` 或强制 SSO。

### 7. 401 处理

HTTP 401 或配置的业务登出码 → 以当前路径为回跳 URL，整页跳转 SSO。不要走 SPA 内登录表单。

### 8. 验收

执行 [reference/acceptance.md](reference/acceptance.md)。必选 AC 未通过前不要合 PR。

## 反模式

| 不要 | 应当 |
|------|------|
| 把 localStorage JWT 当会话 SSOT | Cookie + info（+ sessionValid） |
| 强制要求占位 `gateway-cookie-session` | 仅可选遗留；优先 sessionValid |
| info 4003 仍跳 SSO | 展示注册提示 / 503 |
| 登出缺少绝对 `continue` | `origin + basename + path` |
| 调用已废弃的 `GET /system/user/list` | 只用 `POST /iam/user/v2/page2` |
| 盲目照抄 deck/metadata | 对齐契约；React 可参考 foundation 示例 |

## PR 说明模板

```text
Gateway SSO 接入
- 前置条件：负责人已确认 X-App-Id + servicePaths
- 行为：contract.md（info 500 降级、logout continue 绝对地址）
- AC：acceptance.md（列出已通过的 ID）
```

## 更多资料

- [reference/contract.md](reference/contract.md) — API、请求头、错误矩阵、redirect/continue
- [reference/prerequisites.md](reference/prerequisites.md) — 写代码前的人工门禁
- [reference/acceptance.md](reference/acceptance.md) — AC 清单
- [examples/foundation-react.md](examples/foundation-react.md) — eimosp-foundation-web 的 React 映射
