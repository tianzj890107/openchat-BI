# Cockpit 会话 PostgreSQL 主存储

## 会话类型

| 类型 | 入口 | 主存储 |
| --- | --- | --- |
| WorkBench | `/api/chat`、`/api/choice`、`/api/conversations` | 现有 WorkBench 会话链路 |
| Cockpit | `/cockpit/assistant`、嵌入式对话和 `/api/analysis360` 的聊天、澄清、历史入口 | `bi_agent_analysis360_sessions` |

Cockpit 表复用会话 PostgreSQL 连接，以 `(tenant_id, user_id, session_id)` 定位记录，保存标题、归档时间、最后更新时间、前端回看快照及服务端续聊状态。列表、详情、归档、聊天及澄清使用同一归属条件。数据库不可用时接口返回可重试错误。

### 登录和历史归属

独立助手、嵌入会话、总览侧栏和深度分析使用[同一份账号约定](../../API/provided/mal-user-account.md)。页面参数 `userAccount` 由页面脚本转换为 `X-User-Account`。API 从 MAL 请求上下文读取一次校验后的账号，保留前导零。旧 `X-User-Id`、`X-Cockpit-Identity-Key` 和 `COCKPIT_SESSION_GATEWAY_SECRET` 不再参与身份判断。前端不传密钥，交互请求缺少账号不会回退到 395。

网关按登录态核对或重写账号，移除客户端提交的租户与网关凭据，限制对服务的直接访问。裸数字账号无法证明身份。启用 `MAL_ACCOUNT_GATEWAY_SECRET` 时，网关须向服务端注入匹配的 `X-MAL-Gateway-Key`，缺失或不符返回 401。

| 部署 | 租户归属 |
|---|---|
| 单租户 | 默认 `default`。复用已有租户时在服务端设置 `COCKPIT_TENANT_ID`。无需前端传租户。若网关同时传租户，两者须一致 |
| 多租户共享服务 | 不设固定租户，启用 MAL 网关凭据，网关从登录态为每次请求注入 `X-Tenant-Id`，在入口拒绝缺少租户的请求。服务不接受未经网关凭据验证的动态租户 |

深度分析交接 ID 仅创建账号及租户可以预览或消费，覆盖 `/api/analysis360/chat` 和历史兼容入口 `/api/chat`。其他范围按交接不存在处理。

### 已有数据

- 表结构不变。新记录的 `user_id` 为 `mal:<userAccount>`，例如 `mal:00364`。此前数字用户 ID 不会凭同号被认领。上线前核对原用户 ID 未使用该保留前缀。
- 原 PG 表旧账号使用只读文件 `COCKPIT_LEGACY_ACCOUNT_MAP`，从租户到 MAL 账号再到旧用户 ID。例如 `{"alpha":{"00364":"old-alice","365":"old-bob"}}`。需先确认映射关系和租户，单租户默认使用 `default`。同租户一个旧 ID 只能对应一个账号，禁止指向 `mal:` 范围。文件不可读或映射冲突时会话请求返回 503。
- 配置后列表合并当前账号和明确映射的旧记录。已有会话在原位置续聊和归档，新会话按当前账号保存。ID 冲突时当前记录优先，即使已归档也不显示同 ID 的旧记录。没有映射的历史保留原状，不自动迁移。
- 旧 JSON 和会话镜像继续按 `COCKPIT_LEGACY_OWNER_MAP` 逐会话指定归属。例如 `{"old-session":{"tenant_id":"alpha","user_id":"mal:00364"}}`。原映射中的旧用户 ID 也可通过上述账号映射访问。保留源文件和镜像，不覆盖已有会话。

### 执行和回看

每次 Cockpit 请求从 PG 恢复模型消息、分析口径、360 范围、证据和待澄清状态。关键执行结束或暂停等待澄清时，服务端先提交状态再发送终态事件。前端按终态附带的会话修订号提交展示快照，过期快照被拒绝。数据库会话锁保护同一用户同一会话的运行及归档。重启后缓存为空也可按快照重建后端执行状态。

### 验收

红测覆盖匿名请求、伪造身份、两个用户同会话 ID、旧历史按映射读取、重启后的追问以及旧前端快照覆写。用隔离 PG 核对建表、持久化、客户端回看、归档和范围隔离。
