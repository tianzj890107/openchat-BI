# 会话与 Cockpit 卡片数据库操作手册

核对日期 2026-12-15。以下表结构和读写行为来自仓库实现，运行实例的库名、schema、启用模式和现有数据应以环境配置及只读查询为准。

## 先确定查哪张表

| 要查的数据 | 位置 | 行的标识 |
| --- | --- | --- |
| Workbench 普通对话、报表对话 | 主记录在 `dataset/conversations/<id>.json`，启用 PostgreSQL 时同步到 `bi_agent_conversations` | `kind = 'workbench'` 加 `id` |
| 储小策独立页、Cockpit 首页嵌入对话、当前 Cockpit 360 会话接口 | PostgreSQL 主表 `bi_agent_analysis360_sessions` | `tenant_id`、`user_id`、`session_id` |
| 旧版 360 会话 | `dataset/analysis360-history/<id>.json` 及 `bi_agent_conversations` 中的历史记录 | `kind = 'analysis360'` 加 `id` |
| Workbench 上传附件 | PostgreSQL 启用时用 `bi_agent_reports`，否则用 `dataset/uploaded_reports/` | 附件 `id` |
| PDT 对接的 Cockpit AI 组件结果 | PostgreSQL `bi_agent_cockpit_component_results`，读取端点 `POST /api/cockpit/ai-components/query` | `dataset` 加 `scope_key` |
| Cockpit 分析历史、普通页面发布 | `dataset/cockpit/history.sqlite3`，结果在 `analyses` 或 `page_snapshots` | 分析 ID、快照 ID，发布索引按范围定位 |
| 客户交付的固定年度卡片 | `dataset/cockpit/frozen-annual.sqlite3`，结果在 `annual_releases` | 版本 `version`，当前版本由 `annual_head` 指向 |

对话里生成的表格、图表和工具结果随会话保存，在 Workbench 的 `payload.agentkit.turns` 或 Cockpit 的 `turns` 里查。旧 Workbench 记录还可能只有 HTML 快照。正文、证据和附件原文可能包含业务数据，巡检先查元数据和数量。

Process360 MCP 的风险或待办推送记录另存于 `PROCESS360_STORE_PATH` 指定的 SQLite 库，默认 `dataset/process360/runtime.sqlite3`。其中 `drafts`、`actions` 保存草稿和动作，`executions`、`receipts` 保存调用审计和回执。[Process360 存储代码](../bi_agent/process360/store.py)

## PostgreSQL 连接和查表

应用优先使用 `CONVERSATION_PG_HOST`、`CONVERSATION_PG_PORT`、`CONVERSATION_PG_DATABASE`、`CONVERSATION_PG_USER`、`CONVERSATION_PG_PASSWORD` 和 `CONVERSATION_PG_SCHEMA`。显式启用 `CONVERSATION_STORE=postgres` 时，部分连接项可从 `PROCESS360_PG_*` 或 `WORKBENCH_PG_*` 回退。应用表 schema 独立使用 `CONVERSATION_PG_SCHEMA`，缺省为 `public`。PDT 默认命中内置会话目标，默认数据库为 `ywln_gov`。组件读取在常规配置未命中时还会尝试内置目标。`CONVERSATION_STORE=off` 同时关闭该回退，Workbench 仍可用本地会话文件，当前 Cockpit 360 会话需要 PostgreSQL。[连接配置实现](../bi_agent/web/conversation_pg.py)

用数据库管理员提供的只读连接和实际 schema。以下示例使用名为 `analytics_readonly` 的 libpq 服务。会话和附件表由应用按需建表，组件结果表在首次成功发布时创建。先确认表是否存在，再执行对应章节的查询。

```bash
PGSERVICE=analytics_readonly psql -X -v ON_ERROR_STOP=1
```

```sql
\set store_schema public
BEGIN READ ONLY;
SELECT current_database() AS database_name, current_user AS role_name;
SELECT table_name, ordinal_position, column_name, data_type, is_nullable, column_default
FROM information_schema.columns
WHERE table_schema = :'store_schema'
  AND table_name IN (
    'bi_agent_conversations', 'bi_agent_analysis360_sessions',
    'bi_agent_reports', 'bi_agent_cockpit_component_results'
  )
ORDER BY table_name, ordinal_position;
COMMIT;
```

## 用户会话和附件字段

### `bi_agent_conversations` · Workbench 会话镜像

| 字段 | 类型 | 写入内容 |
| --- | --- | --- |
| `kind` | text | `workbench`，历史兼容值 `analysis360` |
| `id` | text | 会话 ID，与 `kind` 组成主键 |
| `title` | text | 根据第一条真实用户问题生成的标题，镜像列最多 200 字符 |
| `payload` | jsonb | 会话文件的完整 JSON 快照 |
| `updated_at` | timestamptz | 镜像最近写入时间，可与快照内时间对照 |

| `payload` 内字段 | 内容 |
| --- | --- |
| `id`、`mode`、`schema_version`、`title_version` | 标识、`data` / `report` 模式，以及格式和标题算法版本 |
| `title`、`first_user_question`、`created_at`、`updated_at` | 会话标题、首问和原始会话时间 |
| `messages`、`message_count`、`turn_count`、`preview` | 消息、轮次统计和历史列表摘要 |
| `agentkit` | 结构化 `version`、`turns`，以及按需保存的 `handoff`、`runtimeMode`、`reportContext`、`pendingChoice` |
| `agentkit.reportContext` | `reportIds`、`withDb`、`generated`，用附件 ID 查 `bi_agent_reports` |
| `chat_html`、`dashboard_html`、`ontology_html`、`tools_html`、`llm_html`、`sop_steps` | 兼容旧界面的渲染快照及步骤状态 |
| `source_config`、`analysis_context`、`recovery_state` | 数据源元信息、分析范围和恢复信息。数据源配置经过白名单处理，老记录可能缺少部分字段 |
| `archived_at` | 归档时间，存在时从活跃列表隐藏，记录仍可在原存储中定位 |

Workbench 保存先写文件，然后尽力同步 PG。排查历史以会话文件为准，镜像连接、行数和最近状态可用 `GET /api/conversations/mirror` 辅助确认。镜像表的主键只有 `kind` 和 `id`，用户归属要从上层应用权限核对。旧版 `analysis360` 的 JSON 格式可能只有 `title`、`turns`、`updated` 等字段。[会话快照写入](../bi_agent/web/conversations.py) · [镜像保存和恢复](../bi_agent/web/conversation_pg.py)

```sql
BEGIN READ ONLY;
SELECT kind, count(*) AS total,
       count(*) FILTER (WHERE payload->>'archived_at' IS NOT NULL) AS archived,
       max(updated_at) AS latest_write
FROM :"store_schema".bi_agent_conversations
GROUP BY kind;

\set conversation_id 'replace-with-conversation-id'
SELECT id, title, payload->>'mode' AS mode,
       payload->>'turn_count' AS turn_count,
       payload #> '{agentkit,reportContext,reportIds}' AS report_ids,
       payload->>'archived_at' AS archived_at, updated_at
FROM :"store_schema".bi_agent_conversations
WHERE kind = 'workbench' AND id = :'conversation_id';
COMMIT;
```

### `bi_agent_analysis360_sessions` · Cockpit 会话主表

| 字段 | 类型 | 写入内容 |
| --- | --- | --- |
| `tenant_id`、`user_id`、`session_id` | text | 租户、登录用户、会话 ID，三列组成主键 |
| `title` | text | 首问或默认标题，应用首次写入最多 120 字符 |
| `turns` | jsonb | 给界面回看的结构化轮次，默认 `[]` |
| `runtime` | jsonb | 模型消息和恢复状态，默认 `{}` |
| `revision` | bigint | 服务端检查点版本，默认 0，首个新检查点为 1 |
| `updated_at` | timestamptz | 最近服务端检查点更新时间 |
| `archived_at` | timestamptz，可空 | 归档时间，活跃列表只读空值行 |

`runtime` 包含 `messages`、`first_question`、`analysis_context`、`recovery`、`run`、`handoff`、`pending_choice`、`pending_siblings`。`run` 记录本体版本、当前范围、允许的查询、查询次数、证据、判定记录和编号。`pending_choice` 存待澄清的工具调用 ID、问题与选项。

服务端在一轮结束或等待澄清时保存 `runtime` 并递增 `revision`。界面随后用同一个修订号保存 `turns`。模型每轮可能产生多条消息，两个计数使用不同的单位。运行态已有最新一轮、界面却看不到时，先核对前端是否提交了当轮快照。旧 360 记录按 `COCKPIT_LEGACY_OWNER_MAP` 的明确归属导入，源记录保留，导入的记录可能只有 `turns`。用 Cockpit 已登录入口查 `GET /api/analysis360/history` 和 `GET /api/analysis360/history/{session_id}`，按完整三元组在数据库定位。[表结构和并发写入](../bi_agent/web/cockpit_sessions.py) · [会话归属与历史兼容](specs/cockpit-session-postgres.md)

需要归档时用相应应用入口。Workbench 的 `POST /api/conversations/{cid}/archive` 维护文件和镜像，Cockpit 的 `POST /api/analysis360/history/{session_id}/archive` 维护用户归属及会话锁。归档后的记录可继续通过只读 SQL 排查。

```sql
\set tenant_id 'replace-with-tenant-id'
\set user_id 'replace-with-user-id'
BEGIN READ ONLY;
SELECT session_id, title, revision, updated_at, archived_at,
       jsonb_array_length(turns) AS ui_turns,
       CASE WHEN jsonb_typeof(runtime->'messages') = 'array'
            THEN jsonb_array_length(runtime->'messages') ELSE 0 END AS saved_messages,
       COALESCE(jsonb_typeof(runtime->'pending_choice') = 'object', false) AS awaiting_choice
FROM :"store_schema".bi_agent_analysis360_sessions
WHERE tenant_id = :'tenant_id' AND user_id = :'user_id'
ORDER BY updated_at DESC
LIMIT 50;
COMMIT;
```

### `bi_agent_reports` · 对话附件

| 字段 | 类型 | 写入内容 |
| --- | --- | --- |
| `id` | text | 附件主键，对应 `reportIds` 元素 |
| `summary` | jsonb | 列表元数据，含文件名、扩展名、大小、上传时间、页数、文本长度、表格数和预览 |
| `parsed` | jsonb | 解析元数据、提取正文、Markdown 表格和解析警告 |
| `original` | bytea | 原始文件字节 |
| `sha256` | text | 原始文件的 SHA-256 |
| `archived_at` | timestamptz，可空 | 附件归档时间 |

```sql
\set report_id 'replace-with-report-id'
BEGIN READ ONLY;
SELECT id, summary->>'filename' AS filename,
       summary->>'uploaded_at' AS uploaded_at,
       summary->>'size_bytes' AS size_bytes, sha256, archived_at
FROM :"store_schema".bi_agent_reports
WHERE id = :'report_id';
COMMIT;
```

## Cockpit 卡片数据字段

### PostgreSQL · `bi_agent_cockpit_component_results`

| 字段 | 类型 | 写入内容 |
| --- | --- | --- |
| `dataset` | text | `prototype` 或 `published`，使用 check 约束 |
| `scope_key` | text | 业务范围摘要，与 `dataset` 组成主键 |
| `request` | jsonb | `cardId`、`filters`、`viewpoint`，按卡片类型附带 `node` |
| `data` | jsonb | 组件响应。同一列保存总结卡的 `content`、风险卡组的 `items`，或明细表的 `slots.tableFields`、`rows`，按组件还可有 `datasets` 等字段 |
| `code` | integer | 成功码，新发布写 200，表约束兼容旧值 0 |
| `published_at` | timestamptz | 发布版本时间，正式发布用证据采集时间 |

`scope_key` 由标准化后的卡片标识、视角值及筛选条件生成。风险分析复用卡片 ID 时，节点决定写到哪个业务范围。筛选顺序和展示别名不改变范围。同一数据集同一范围只保留最新一行，严格较新的 `published_at` 才更新，重复范围的批次会被拒绝。

**当前查询端点固定读 `prototype`。** `scripts.seed_cockpit_component_results` 写 `prototype`，`scripts.publish_cockpit_components --publish` 写 `published`。写入正式集后页面缺数据，先同时检查两种数据集，再检查卡片 ID、节点、视角和日期筛选。接口返回 HTTP 200 且业务码为 10003 表示没有匹配结果，503 要检查配置或库表可用性。[读写实现](../bi_agent/cockpit/component_results.py) · [正式发布入口](../scripts/publish_cockpit_components.py)

```sql
BEGIN READ ONLY;
SELECT dataset, count(*) AS rows, max(published_at) AS latest_write
FROM :"store_schema".bi_agent_cockpit_component_results
GROUP BY dataset;

\set card_id 'replace-with-card-id'
SELECT dataset, scope_key, request->>'cardId' AS card_id,
       request #>> '{node,nodeId}' AS node_id,
       request #>> '{viewpoint,value}' AS viewpoint,
       request->'filters' AS filters, code, published_at,
       jsonb_typeof(data) AS data_type, pg_column_size(data) AS data_bytes
FROM :"store_schema".bi_agent_cockpit_component_results
WHERE request->>'cardId' = :'card_id'
ORDER BY published_at DESC
LIMIT 50;
COMMIT;
```

有卡片证据文件时，可先生成预览并验证字段。获准向指定隔离联调库写入正式结果后，用发布脚本校验并提交整个批次。DSN 文件由调用方保管，目标 schema 须已存在。

```bash
python -m scripts.publish_cockpit_components --evidence /path/to/evidence.json

python -m scripts.publish_cockpit_components --evidence /path/to/evidence.json \
  --publish --result-dsn-file /secure/path/test.dsn --result-schema public
```

### SQLite · `dataset/cockpit/history.sqlite3`

| 表 | 字段 | 内容 |
| --- | --- | --- |
| `analyses` | `id`、`scope`、`body`、`status`、`updated` | 分析结果。JSON `body` 含 `context`、`result`、`evidence`、`events`、`error`、`progress` 和时间 |
| `publications` | `scope`、`analysis_id`、`created` | 一个范围当前发布的分析，指向 `analyses.id` |
| `publication_views` | `view_key`、`stage`、`scope` | 视角和环节对应的发布范围 |
| `period_publications` | `key`、`identity`、`period`、`stage`、`filters`、`analysis_id`、`view_key`、`updated` | 按身份、期间、环节、筛选的发布索引 |
| `page_snapshots` | `id`、`scope`、`body`、`source_time` | 整页版本，`body` 保存各环节的卡片结果和数据时间 |
| `page_snapshot_views` | `scope`、`snapshot_id` | 当前页面版本，指向 `page_snapshots.id` |
| `analysis_stage_evidence` | `analysis_id`、`stage`、`fingerprint`、`queries`、`updated` | 环节查询与证据指纹 |
| `ai_table_snapshots` | `cache_key`、`identity`、`table_key`、`scope_key`、`body`、`created`、`updated` | AI 明细表最近成功的分页快照 |
| `ap_results` | `id`、`identity`、`body`、`created`、`expires` | AP 取数回执及过期时间，`body` 包含请求、响应和连接标识等 |
| `cockpit_diagnostics` | `id`、`identity`、`stage`、`analysis_id`、`created`、`body` | 失败诊断，按分析 ID 追溯 |

`page_refresh`、`refresh_plans` 和 `analysis_inventory` 管刷新流程和索引状态，`tasks` 管行动草稿。卡片取当前版本时走发布索引。有多条历史时，以已发布指针定位展示内容。[SQLite 结构与写入](../bi_agent/cockpit/store.py)

```bash
sqlite3 -readonly dataset/cockpit/history.sqlite3
```

```sql
SELECT p.scope, p.analysis_id, a.status,
       json_extract(a.body, '$.context.stage') AS stage,
       datetime(p.created, 'unixepoch') AS published_utc
FROM publications AS p
JOIN analyses AS a ON a.id = p.analysis_id
ORDER BY p.created DESC LIMIT 30;

SELECT p.stage, p.period, p.analysis_id, a.status,
       datetime(p.updated, 'unixepoch') AS updated_utc
FROM period_publications AS p
LEFT JOIN analyses AS a ON a.id = p.analysis_id
ORDER BY p.updated DESC LIMIT 30;
```

### SQLite · `dataset/cockpit/frozen-annual.sqlite3`

| 表 | 字段 | 内容 |
| --- | --- | --- |
| `annual_releases` | `version`、`body`、`created` | 年度卡片发布版本，`body.period` 为年度，`body.items` 包含环节和独立卡片 |
| `annual_head` | `id`、`version` | `id = 1` 指向当前发布版本 |
| `annual_job` | `id`、`status`、`error`、`updated` | 最近年度任务状态及错误 |
| `annual_progress` | `id`、`body` | 年度任务的细分进度 |

成功发布后先保存新版本，再移动当前指针。手动分析按环节或卡片发布，失败项可从任务进度与分析诊断中追溯。[年度卡片发布存储](../bi_agent/cockpit/frozen.py)

```bash
sqlite3 -readonly dataset/cockpit/frozen-annual.sqlite3
```

```sql
SELECT h.version, json_extract(r.body, '$.period') AS period,
       datetime(r.created, 'unixepoch') AS published_utc
FROM annual_head AS h
JOIN annual_releases AS r ON r.version = h.version
WHERE h.id = 1;

SELECT status, error, datetime(updated, 'unixepoch') AS updated_utc
FROM annual_job WHERE id = 1;
```
