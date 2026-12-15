# 示例映射 — eimosp-foundation-web（React）

**状态**：仅供对照。其他技术栈须满足 [contract.md](../reference/contract.md)，而非这些路径本身。

本 skill 的行为 SSOT 已对照该仓库的 Cookie / `sessionValid` 模型校验（含登出绝对 `continue`、info body `500` 资料降级）。

## 模块映射

| 关注点 | 位置 |
|--------|------|
| 登录 / 登出 / 清理 / 跳转 | `src/features/auth/gateway-auth.ts` |
| Bootstrap + 4003 分类 | `src/features/auth/session-bootstrap.ts` |
| Info code 辅助（含 500） | `src/features/auth/info-response-utils.ts` |
| UserInfo 归一化 | `src/features/auth/eimos-auth-map.ts` |
| `sessionValid` / `getIsLogin` | `src/features/auth/authStore.ts` |
| Auth-ready 生命周期 | `src/features/router/authRoutesLifecycle.ts` |
| 守卫 + loader | `src/pages/layout.tsx` |
| 登出空白路由 | `src/pages/(blank)/login-out/index.tsx` |
| IAM API | `src/service/api/auth.ts` |
| URL 常量 | `src/service/urls/auth.ts` |
| 绝对 redirect/continue helper | `src/utils/common.ts` → `buildGatewayAbsoluteRedirectValue` |
| `authRequest` + credentials | `src/service/request/requests.ts` |
| `X-App-Id` | `src/service/request/shared.ts` → `applyXAppIdHeader` |
| 401 / 登出码 | `src/service/request/error.ts` |
| 用户 page2 | `src/service/urls/system-manage.ts` / IAM page2 调用方 |

## 行为要点（勿回退）

1. **登录标记**：`getIsLogin` = `sessionValid || Boolean(userInfo.userId)` — 不是占位 token。
2. **登出**：`buildLogoutUrlWithContinue(logoutUrl, continueUrl)`，其中 `continueUrl = buildGatewayAbsoluteRedirectValue(...)`。
3. **Info 500**：`isInfoProfileDegradedCode` → 告警 + 经 `setSessionValid(true)` 保持会话。
4. **Info 4003/403003**：`api_not_registered` → layout 抛 503 风格响应；不跳 SSO。
5. **Gateway base**：`/api/gateway2`；路径如 `/gw-bff/api/auth/logout`、`/iam/sysAndUser/info`。

## 移植清单

把思路迁到其他框架时：

- [ ] 重写 helpers；不要直接 import 该应用的 Redux/router API
- [ ] 契约决策表保持一致
- [ ] 重新跑 [acceptance.md](../reference/acceptance.md)
