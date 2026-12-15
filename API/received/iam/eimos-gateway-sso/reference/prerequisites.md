# 前置条件（人工）— Agent 写代码之前

Agent **只做核验**。应用/API 注册与网关挂载由人工确认。

## 需交付给 Agent 的材料

| 项 | 示例 | 说明 |
|----|------|------|
| `X-App-Id` | `（控制台发放）` | 禁止编造；按交付值写入 env/代码 |
| `servicePath` 列表 | `gw-bff/api/auth/login`、`gw-bff/api/auth/logout`、`iam/sysAndUser/info`、… | 已挂在该 AppId 下 |
| gateway2 确认 | 所有 HTTP 走 `/api/gateway2/...` | 默认不要直连 `{domain}/api/deck` 等 |
| 环境域名 | 如 `cdt-dev.eimos.com` | 开发常为 `local.{domain}` + hosts |

## 最低需注册的 servicePath

| servicePath | Method | 缺失时 |
|-------------|--------|--------|
| `gw-bff/api/auth/login` | GET | 无法发起 SSO |
| `gw-bff/api/auth/logout` | POST | 登出只能清本地状态 |
| `iam/sysAndUser/info` | GET | bootstrap **4003**；禁止无限 SSO |
| `iam/user/v2/page2` | POST | 仅产品需要用户选择器时 |

## Agent 预检清单

```text
[ ] 任务/PR 已提供 X-App-Id
[ ] 任务/PR 已提供 servicePath 列表或完整 gateway2 URL 样例
[ ] 任务/PR 已确认 /api/gateway2 前缀（非遗留直连路径）
[ ] 负责人确认目标环境控制台注册已完成
[ ] 本地 hosts（如需要）：127.0.0.1 local.{domain}
[ ] 环境 auth/base URL 指向 {domain}/api/gateway2
```

**若任一项未勾选**：输出缺失项；**停止**。不要自行打开应用 / 后台 API 控制台去取 AppId。

## 常见控制台入口（随环境而变）

按目标环境替换主机：

- 应用管理（获取 AppId）
- 后台 API（在该应用下注册 `servicePath`）

具体 URL 因环境而异；不要把单一主机写死成通用值。
