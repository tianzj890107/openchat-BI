# eimosp-ontology-agentic-analytics 变更记录（2026-12-14 至 2026-12-18）

> 本文档记录 2026-12-14（周一）至 2026-12-18（周五）当周的最终变更。
> 建立于 2026-12-14，按周直接维护。

## 维护规则

- 当周变更直接写入本文档。
- 相关修改合并为一条记录，记录截至当周的最终行为。

## 储小策助手复用智能分析

- 2026-12-14，Cockpit 独立助手、嵌入对话和卡片深度分析接入 Workbench 的分析 SOP 与工具。储能经营口径由 Skill 提供，登记查询与按证据下钻由共享工具访问绑定的储能数据源。支持命中本体查看和扩散，旧工具退出新会话执行，历史回看、续聊与待澄清恢复继续使用原 PostgreSQL 会话。涉及 `bi_agent/analysis360`、`bi_agent/tools`、`bi_agent/web/app.py` 和 AgentKit。
- 2026-12-15，Cockpit 嵌入会话按 iframe 可见高度显示，消息区独立滚动，输入框贴合可见区域底边。独立助手的「返回主页」优先返回打开它的前端，保留同标签页历史中的路径和筛选条件。涉及 AgentKit、Cockpit 首页布局及嵌入规格。


## DeepSeek reasoning_content 回传报错兼容

- 2026-12-15，`bi_agent/llm/deepseek_compat.py` 扩大 reasoning 协议错误的识别文案：除 `passed back / missing / required` 外，`must be provided / must be returned` 等 400 也会触发历史工具轮次转只读观测并关闭 thinking 的重试。
- 继续使用 OpenAI Chat Completions 兼容链路（不使用已确认异常的 `/v1/messages`）；历史缺少 `reasoning_content` 的工具轮次会以 user 观测回放，避免 DeepSeek 400。
- 验证：`tests/test_deepseek_protocol_fallback.py` 14 项通过。

## 数据库操作手册

- 2026-12-15，新增 `docs/database-operations.md`，覆盖 Workbench 和 Cockpit 会话、对话附件、PG 卡片结果及 SQLite 卡片发布的表结构、字段、只读巡检和写入入口。记录当前组件查询与正式发布使用的数据集，便于排查写入后未展示。


## 储小策 V1.6 双视角卡片生成全量接入

- 2026-12-15，按亿纬锂能四份工作簿（总裁/产品部 V1.6 需求说明书与两份本体工作簿）补全 38 条 AI 分析需求对应的 24 个 `cardId`、26 个查询范围的正式生成逻辑。新增规则层、证据模型及增长、转化、客户、订单/结构、交付、概览六组 builder；数值、阈值和 L1–L4 等级由程序确定性计算，缺失分档（系统类/新产品推新、合同签订整卡、仅严重超期触发的平均转化周期）不补造等级。
- 两个视角共用同一管线，按各自需求/本体区分组织维度标签（产品部/销售部）、客户分级统计范围（总裁两类/产品部四类）、组织结构维度（区域国内海外/销售部运营商集成商）、结构风险关注主体和总裁视角市场排名下降 L4 条件；差异与边界约定写入 `docs/specs/chuxiaoce-v16-component-publisher.md`。
- 卡片读取默认数据集由 `prototype` 切换为 `published`；原型样例继续隔离在 `prototype`。`API/provided/cockpit-component-results.md` 同步夜间发布范围与证据字段说明。
- 主要文件：`bi_agent/cockpit/component_{rules,evidence,format,growth,customers,conversion,orders,delivery,overview,market,publisher}.py`、`bi_agent/cockpit/component_results.py`、`tests/test_cockpit_component_v16.py` 及组件测试。
- 验证：`tests/test_cockpit_component_v16.py`、`tests/test_cockpit_component_publisher.py`、`tests/test_cockpit_component_results.py` 共 44 项通过，7 项数据库测试因缺少 `COCKPIT_TEST_PG_DSN` 跳过。

## 卡片读取并发连接偶发 503 防护

- 2026-12-15，`POST /api/cockpit/ai-components/query` 在并发加载多张卡片时偶发连接超时返回 `503 / 10006`（实测约 3.17s，命中 PG `connect_timeout=3`；顺序请求与直连数据库均正常）。卡片读取副本将连接超时提高到 10 秒，并在 `OperationalError`/`InterfaceError` 时重试一次；表不存在等其他数据库错误仍立即返回 10006。
- 验证：`tests/test_cockpit_component_results.py` 新增重试与读超时用例，组件测试 45 项通过、7 项数据库测试跳过。

## GitLab CI 离线安装绕过公网构建依赖

- 2026-12-15，master 流水线 4706 的 `unit-tests` 在 `pip install -e . --no-deps` 阶段失败：pip 构建隔离去 `mirrors.aliyun.com` 拉取 `setuptools>=68.0` 超时。`.gitlab-ci.yml` 改为 `--no-build-isolation`，直接使用镜像预装的构建工具与依赖，不再访问外网。
- 2026-12-15，新增 `docs/specs/chuxiaoce-v16-acceptance-and-next-steps.md`，按总裁视角 38 条需求记录验收结果、10 组反例与联调条件。双视角 52 个范围在内存替代数据库时回读一致，实际数据、权限及 PostgreSQL 端到端验收仍待完成。

## 构建链路去除 Aliyun 依赖

- 2026-12-15，已离线构建并推送依赖基础镜像 `swr.cn-east-3.myhuaweicloud.com/release/eimosp-ontology-agentic-analytics-deps:deps-ee207690b3e8` 到 SWR。`Dockerfile` 默认 `BASE_IMAGE` 改为该依赖镜像，移除构建期从公网 PyPI 安装依赖的回退逻辑；依赖校验失败时构建快速退出，不再长时间重试。使用 `--network=none` 验证主镜像离线构建成功。
- `.gitlab-ci.yml` 改为 `--no-index --no-build-isolation` 并设置 `PIP_NO_INDEX=1`；`Dockerfile.deps` 默认包源改为 `https://pypi.org/simple/`，`scripts/build_deps_image.sh` 支持通过环境变量 `PIP_INDEX_URL` 覆盖。
- 涉及 `Dockerfile`、`Dockerfile.deps`、`.gitlab-ci.yml`、`scripts/build_deps_image.sh`、`DEPLOYMENT.md` 与 `tests/test_docker_defaults_and_local_secrets.py`；验证：Docker 默认值测试与 V1.6 卡片测试 23 passed、1 skipped、155 subtests passed。

## PDT 本体权限账号透传补齐

- 2026-12-15，Cockpit 助手、历史会话、澄清、子图和深度分析交接改用 MAL 的 `X-User-Account`，取消旧用户头与 Cockpit 专用密钥依赖。账号与租户共同隔离会话及交接，旧 PG 记录支持按服务端显式映射原地续聊。涉及 `bi_agent/web/cockpit_sessions.py`、`bi_agent/analysis360/handoff.py`、账户中间件、Web 路由、对接文档及隔离回归测试。
- 2026-12-15，补齐需要 `X-User-Account` 的调用链：Cockpit 刷新调度线程、AI 表格预热线程和启动时的本体库目录读取使用服务端后台账号（`MAL_BACKGROUND_ACCOUNT`，未配置默认夜间账号 `395`）；X360 流程定义客户端在请求上下文中携带账号头；Cockpit 页内切页路由与深度分析新标签页保留 `userAccount` 查询参数，避免浏览器请求丢失账号头。
- 涉及 `bi_agent/mal_account.py`、`bi_agent/cockpit/refresh.py`、`bi_agent/cockpit/router.py`、`bi_agent/web/app.py`、`bi_agent/x360/client.py`、`bi_agent/web/static/cockpit/{cockpit.js,insight-components/shared.js}` 与 `API/provided/mal-user-account.md`。
- 验证：`tests/test_mal_account.py` 17 项通过；相关 Cockpit/AP/刷新/X360 套件 190 项通过；Node 账号/深度分析/页签导航测试 15 项通过。pytest 在 `cockpit-process360:customer-20261127` 容器内以隔离的 pytest 依赖运行（本机 `.venv` 解释器缺失）。

## 首页风险卡占位项恢复
- 2026-12-15，`overview-risks` 的盈利/履约/现金风险占位项统一为带指标名的 `--` 占位卡（`盈利风险（待开发）`、`履约风险（待开发）`、`现金风险（待开发）`），避免前端按“待开发”内容裁剪后整项消失；同步修正 `component_overview.py` 和 V1.6 卡片测试。临时联调数据中已按此补齐 `published` 的 4 条年度筛选记录。

## 市场预测卡年度筛选兼容
- 2026-12-15，`market-region-growth` 此前只按预测年份范围（2026-2030）存 scope，页面按所选单年度（如 2025）请求时返回 10003。读取层新增市场预测卡的非日期筛选匹配兜底，并已在临时 `published` 数据中为 2025/2026 单年度补充兼容 scope；页面刷新后可正常展示预测数据。
