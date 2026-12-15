# 验收标准 — eimos Gateway SSO

实现完成后执行。**必选**项除非另标为可选。

## 环境准备

```text
# hosts（开发示例）
127.0.0.1 local.cdt-dev.eimos.com

# 按项目启动（示例）
pnpm dev --mode test
```

Cookie 域必须与 `local.*` / 部署主机一致 — 若 Cookie 作用域是 `*.eimos.com`，不要用裸 `localhost`。

## 必选

| ID | 步骤 | 预期 |
|----|------|------|
| AC-001 | 无痕打开 `{origin}{basename}/` 下任意受保护页 | 整页跳到 `gw-bff/api/auth/login`，带 `redirect` query |
| AC-002 | 完成 SSO | 落到 `redirect` 目标；无致命 JS 错误 |
| AC-003 | Network：`GET .../api/gateway2/iam/sysAndUser/info` | 成功路径；可用的 `userId`（或按 AC-013 降级） |
| AC-004 | 应用 → Cookies | gateway 域上有会话 Cookie |
| AC-005 | 刷新受保护页 | 保持登录；不强制 SSO（sessionValid / userId 路径） |
| AC-006 | 点击登出 | 本地鉴权已清；经 `logoutUrl` 或 SSO 跳转 |
| AC-007 | 检查登出导航 URL | 若存在 `post_logout_redirect_uri`，其中 `continue=` 为 **绝对** URL：`https?://{当前 origin}{basename}...` |
| AC-008 | 已登录时强制业务 API 401 | 整页 SSO；回跳 URL 为当前页（绝对 / 可用） |
| AC-009 | info 返回 body code 4003/403003（API 未注册） | **无** SSO 死循环；明确错误 / 注册提示 |
| AC-010 | 登录 `redirect` 取值 | 含应用 basename 的绝对 URL（如 `/foundation/...`） |
| AC-013 | info HTTP OK / 已处理且 body `code=500` | 仍保持已认证（`sessionValid`）；可告警；**不**整页登出 SSO |

## 可选

| ID | 步骤 | 预期 |
|----|------|------|
| AC-011 | 同站第二套 SPA 且共享 storage 前缀（若产品要求） | Cookie 共享时无需重新登录 |
| AC-012 | 用户选择器 | `POST .../iam/user/v2/page2` 有数据；搜索可用；**无** `/system/user/list` |

## 明确非目标

- **不要**要求 `localStorage` 键 `*token* === 'gateway-cookie-session'`
- 在 origin 可用时，**不要**用仅相对路径的 `continue` 通过 AC-007

## 签收

```text
[ ] 目标环境必选 AC 已通过
[ ] PR 中已记录 X-App-Id / servicePaths
[ ] 代码中无已废弃的 user-list 回退
```
