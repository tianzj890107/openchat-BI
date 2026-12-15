# 全流程 Agent 的本体输入与输出契约（只读梳理）

> 任务性质：只读梳理，只分析、不改代码。
> 代码基线：`feature/20251031` @ `7ffc324`（2026-11-16）。
> 目的：把「本体」当作独立产物（不属于 cockpit 分析 Agent 的私有配置），说明
> **全流程 Agent 需要本体的哪些内容作为输入**、**Agent 最终输出什么**，
> 以及本体独立化之后仍然要满足哪些契约、目前还有哪些隐性契约沉淀在代码里。

---

## 0. 一句话结论

全流程 Agent 对本体的依赖可以收敛为 **6 层内容 + 1 层运行契约**：
身份版本（L0）、逻辑模型（L1）、指标口径与 SQL（L2）、判定规则（L3）、
判定对象与链路（风险/根因/建议/链接，L4）、覆盖与修正（L5、C06），
外加**查询能力契约**（L6）与**期间/快照运行契约**（R）。

Agent 的输出则是 **三类结构化结果**：
① 规则路径的卡片结果（findings / causes / analysisDimensions / recommendations /
riskAssessments / ontologyJudgement 等）；
② 模型路径的短卡（`cockpit-cards-v1`：summary / causes / analysisDimensions /
recommendations / findings / limitations）；
③ 发布与追溯记录（period_publications、annual_releases、ontologyTrace、
sourceConfigDigest、measurementDate）。

关键判断：**本体现在是"配置 + 代码共同承载"的半独立状态**——语义（指标定义、规则原文、
风险/根因/建议、链接）已基本进配置，但**判定阈值、层级排序、环节归属、建议动作类型、
罚分档位、版本号等仍硬编码在 `cockpit/*.py` 中**（见第 7 节）。这正是本体"从更高视角独立出来"
时需要迁出的部分。

---

## 1. 边界与术语

### 1.1 本文的「全流程 Agent」

指从驾驶舱取数到卡片发布的一条链，覆盖 7 个业务环节 + 2 个跨环节卡：

| 环节 key | 中文 | 说明 |
| --- | --- | --- |
| `opportunity` | 商机获取 | 商机 V3 规则卡（51 指标）+ 独立的 `opportunity-risk` 风险卡 |
| `quotation` | 报价 | `quote-summary` 等插槽，状态概况为主 |
| `bid` | 投标 | `bid-status-note` / `bid-summary` |
| `contract` | 合同签订 | 贯穿卡片的语义约束（未签 ≠ 无订单） |
| `order` | 订单接收 | `order-sign-summary` / `order-risk-summary` 等 |
| `shipment` | 发货 | `shipment-risk-summary` / `shipment-overdue-note` 等 |
| `combined` | 跨环节共同问题 | 只消费**同期间、同筛选**的已存环节卡，不重复取数 |

环节清单见 `bi_agent/cockpit/data.py:12`（`STAGES`）与
`bi_agent/cockpit/delivery.py:29`（`SLOT_SPECS`，含 15 个插槽的问题定义）。

### 1.2 本文的「本体」

包含两类载体：

- **运行配置**：`bi_agent/cockpit/assets/opportunity-v3/config.json`（商机 V3）、
  `bi_agent/cockpit/assets/sales-shipment/config.json`（销售额×出货量共同问题）。
- **平台级注册表**：`bi_agent/cockpit/assets/ap-query-capabilities.json`
  （154 条查询契约）、`bi_agent/analysis360/assets/global-ontology.json`、
  `bi_agent/web/static/cockpit/metadata/runtime.json`（宿主导航/模板元数据，非本体语义）。

指标/维度/查询的平台规模：107 指标、48 维度、154 查询定义
（依据 `docs/亿纬锂能/bp_local/bp_local_核对报告_20261112.md`）。

### 1.3 两条执行路径（输出契约不同，必须分开说）

| | 规则路径（rule-first） | 模型路径（evidence-first） |
| --- | --- | --- |
| 入口 | `opportunity_v2.py` / `sales_shipment.py` 的 `build_card` | `main_service.analysis_question` → 主服务工具循环 |
| 取数 | 本体 `metrics[*].sql` 参数化执行 | 模型调用 `CockpitEvidenceQuery` 读冻结快照 |
| 判定 | 本体 `rules` 逐条判定，**模型只判"不可判定"的单项** | **全部由模型判定**，服务端只做证据与结构校验 |
| 交付 | 程序直接组装 result | 模型调用 `CockpitDeliverCards` 提交 `Cards` |
| 标识 | `analysisAssembly.cardWriter="rules"`, `modelContract="item-judgement-v1"` | `cardContract="cockpit-cards-v1"` |

两条路径共用同一套本体语义（配置），但**只有规则路径把本体规则当判定依据**；
模型路径拿到的本体信息是"业务约束文本"，不含规则原文（这是当前的一个不对称点，见 8.3）。

---

## 2. 本体作为输入：分层清单

以下按"独立本体产物应当对外提供什么"来分层。括号内为当前落点。

### L0 身份与版本（追溯用）

| 字段 | 用途 | 当前落点 |
| --- | --- | --- |
| `version` | 与运行代码版本号强校验，不一致直接不可用 | `config.json.version` ←→ `RULES_VERSION`（`opportunity_v2.py:43, 254-287`） |
| `ontology` | 本体名称（卡片抬头/追溯） | `config.json.ontology` |
| `source` | 本体源文件路径 + 哈希（作者工作簿 → 运行配置） | `config.json.source`；`load_config` 校验 `"商机 V3 本体源文件与运行配置哈希不一致"` |
| `dictionary` | 字段中文名（证据文案用） | `config.json.dictionary` |
| `enums` | 枚举值 → 中文（9 组） | `config.json.enums` |
| `notes` | 口径说明 / 数据缺口 / 待确认项 | `sales-shipment/config.json` 的 `notes.caliber`、`notes.dataGaps` |

> 独立化要求：版本与源哈希必须由本体自己携带并可校验，Agent 不靠"配置文件名"识别本体。

### L1 逻辑模型（实体与物理映射）

- `logicalEntities`：18 个实体，每个含 `table`（`schema.name` 正则校验）、主键/关联信息
  → `opportunity_v2._table()`（`:327`）。
- `fields`：10 个实体的字段映射（本体字段名 → 物理列名）→ `_columns()`（`:343`）。
- 派生与覆盖项（本体给出"业务口径如何落到物理数据"）：
  - `overrides.customerTier` / `products` / `stage` / `thresholds`
  - `overrides.targetEnergy`（`nativeUnit`、`unitsPerGwh`，默认 `kWh:1e6/MWh:1e3/GWh:1`）
  - `overrides.electricitySource`、`storageCustomerScope`、`recentActivity`、`dynamicCycle`

> 缺失即报错、不降级：`"V3 逻辑实体缺少合法物理表：{entity}"`（`:327`）、
> `"本体 B01 电量单位无法换算：…"`（`:861` 附近）、`"BR-Q06 动态周期倍数未定义"`（`:1765`）、
> `"BR-C09 未定义「近期」窗口"`（`:3010`）、`"本体 B01 未定义阈值"`（`:236`）等。

### L2 指标层（最重要的本体内容）

每个指标需提供：`code`、`name`、`unit`、`definition`（口径定义）、`formula`（或 `rule`）、
`sql`、`resultColumns`、`stage`/`node`。

商机 V3：51 个指标（含 `B01 年度销售目标`、`R01 商机预测缺口`、`R03 签单进度与时间进度差`、
产品类 `C01/C03/C04/C05`、战略客户 `C06/C07/C08/C09`、29 个周期指标 `P0-01…P4-04`、
`sales-shipment` 侧 44 个 `B01…B05 / R01…R10 / O01…O06 / S01…S13 / C01…C10`）。

指标层的三个硬约束（Agent 依赖它们做"不可判定"判断）：

1. **单位不可改写**：模型只能引用本体给出的单位与本轮取值
   （`opportunity_judgement.ONTOLOGY_RULES`，`:61-63`）。
2. **不可替代**：`data.missingInputs` 非空且无可替代指标时，判定结果必须是 `null`
   （`JUDGE_PROMPT`，`:65-73`；`_ask` 里的降级逻辑 `:298-323`）。
3. **SQL 参数只有两个**：`start_date` / `start_exclusive`，观察时点固定为 `observed_at`
   （`sales-shipment/config.json` 头部说明）；共同问题卡当前把窗口**硬编码**在
   `parameters` 里（`DATE '2025-01-01' … DATE '2026-01-01'`），因此页面月份筛选对它**不生效**。

### L3 规则层（判定依据）

- 共同问题：`BR-Q01 销售额实绩口径`、`BR-Q02 出货量实绩口径`、`BR-Q03 目标去重口径`、
  `BR-Q04 有效订单口径`、`BR-Q05 订未发与超期判定`、`BR-Q06 时间进度口径`、
  `BR-Q07 共同分析同期间约束`、`BR-Q08 跨环节不混算`、`BR-DQ01 缺值不补零`，
  以及 `BR-A01…BR-A08`（风险判定条件 + 分级）、`BR-C09`、`RC06`、`RC10~RC12`、`AC11~AC13`、`DR04`。
- 商机 V3：31 条规则，含 `BR-Q04`（战略客户/储能客户名单）、`BR-Q06`（动态周期倍数）、
  `BR-Q07`（投标关联匹配）、`RK07 → RC09` 唯一关联约束等。

每条规则的本体要素：`code`、`name`、`description`（原文）、`trigger`、`result`。
规则原文会**原样**进入模型提示词（`rule_text()`，`:405-408`）。

### L4 判定对象层（本体语义的核心资产）

四张表 + 一张关系图：

- `risks`（商机 8 条 RK 族；共同问题 10 条 R 族）：`description`、`rule`（指向 L3）、
  `indicators`（拆自 `spec["indicators"]`，`,、;；\s` 分隔，`:702-704`）。
- `causes`（8 条 RC 族）：`description`、`rule`、`kind`/`status`、`stage`。
- `advice`（10 条）：`action`、`measure`、`object`、`owner`、`deadline`、`target`、`acceptance`、`tracking`、`priority`。
- `links`：`risk → causes`、`advice → causes` 的两级链。
- 引用完整性是硬校验：未知风险/根因/建议直接不可用
  （`"V3 链路引用未知风险：{risk}"` 等），且 `RK07` 只能关联 `RC09`。

**Agent 对 L4 的三个用法**：

1. 判定对象清单 = 卡片的行集合（每个风险/问题都必须在卡片"本体判定明细"里出现一行，
   无论是否命中）。
2. 根因与建议**不由模型自由生成**，而是按 `links` 取候选；
   建议行 `ownerConfirmed=False` / `deadlineConfirmed=False`（等待人工确认）。
3. 根因"缺数据"会**阻断**模型推理，而不是触发推理（`opportunity_judgement.py:497-556`）：
   合成条目 `code="{risk}-AI"`、`dataGap=True`、原因文案
   "本体根因 … 缺少判定数据（…），未进行模型推理；补齐数据后由规则判定。"

### L5 覆盖与修正

- `businessCorrections`（业务口径修订，1 条）。
- `excluded`（排除项）：如商机 `excluded.metrics = R11 / S03`（`opportunity_v2.py:3153-3156`），
  命中后追加 `S03-P1`、`S03-P2`、`BID-AMBIGUOUS` 等替代记录。
- `excludedRiskCodes` / `riskAssessments`：把"不纳入本卡"的风险显式登记，不静默丢弃。

> 独立化要求：排除与修正必须由本体声明，Agent 只执行；当前 `R11/S03` 的排除逻辑写在代码里，
> 换成另一套本体时会残留。

### L6 查询能力契约（本体与 AP 平台的接缝）

`ap-query-capabilities.json`：154 条 `queries[]`，每条含
`query_key`（形如 `M|YWLN_M0006,YWLN_M0007,…|YWLN_D044|_`）、`filter_contract`、
`signingBasis`、`query_type`。

Agent 侧只接受同时满足以下条件的契约（`query_capabilities.py`）：

- `query_type == 'METRIC'`
- `signingBasis != 'order_derived'`
- `query_key` 以 `|_` 结尾
- 维度集合**完全相等**
- 指标是请求的**子集**
- 过滤条件可匹配

关键事实：平台有 `D|YWLN_D001`（月度维度，`filter_contract` 为空）但**没有任何
"指标 × 月度"查询**；`_signature()` 以"指标编码 + 维度编码集合"为键，
因此**新增月度维度是契约级变更**，不是加个字段。

### R 运行契约（本体外，但 Agent 必需）

| 契约 | 语义 | 落点 |
| --- | --- | --- |
| 期间粒度 | 归一 `YYYY` / `YYYY-MM`；`period_range()` 截断到快照日 | `periods.py:179-205` |
| 快照日 | 固定 `2025-10-31`（`COCKPIT_SNAPSHOT_DATE` 可覆盖） | `periods.DEFAULT_SNAPSHOT_DATE` |
| 默认期间 | 业务月 `2025-10`；年度 = YTD `2025-01-01..2025-10-31` | `periods.default_period()` |
| 观察时点 | `observed_at` 与期间过滤**分离**，不随粒度变化 | 各指标 `parameters` |
| 发布口径 | 年度发布要求 4 位期间 + 同年度各环节卡；月度为**不可表示** | `frozen.validate_release()` |

> 两条数据路径在月粒度上分叉：AP 注册查询按 `period_range()` 注入 `BETWEEN`；
> 卡片自带 SQL（25 指标查询、`sales-shipment` 指标）窗口硬编码，页面筛选无效。
> 这是"本体独立"之后必须由本体显式声明的一件事：**该指标的窗口由谁决定**。

---

## 3. 逐环节输入矩阵

| 环节/卡片 | 主要本体输入 | 判定方式 | 备注 |
| --- | --- | --- | --- |
| `opportunity`（商机 V3） | L0 全部 + L1 全部 + L2 51 指标 + L3 31 规则 + L4 8/8/10/8 + L5 + L6 | 规则判定；模型只判不可判定单项 + 语义改写 | 证据与数值由程序复核 |
| `opportunity-risk` | L4 风险清单 + L2 指标 + 期间 | 规则 | 独立发布项（`INDEPENDENT_ITEMS`） |
| `quotation` | 报价状态枚举（`enums`）+ 状态类指标 | 模型（状态概况） | `actions=False`，不出根因 |
| `bid` | 投标状态枚举 + `S03` 周期 + `BID-AMBIGUOUS` | 模型（异常定位） | 不判根因 |
| `order` | `O01…O06` 指标 + `BR-Q04 有效订单口径` | 规则（订单卡）/模型（结构卡） | 结构分布 ≠ 原因 |
| `shipment` | `S01…S13` + `BR-Q05` + `BR-DQ01` | 规则/模型 | 上游储备不足只作假设 |
| `combined` | **不取数**，只消费同期间同筛选的环节卡 + `BR-Q07`/`BR-Q08` | 模型（合议） | 口径冲突时只各自观察 |
| `sales-shipment-issues` | L2 44 指标 + `issues` 阈值 + `IS01–IS08`/`DQ01–DQ06` | 规则 | 模型只写三段摘要 |

商机卡与共同问题卡的**编码空间不同**（RK/RC 族 vs R/IS/DQ 族），
Agent 以 `code` 字符串为键贯穿全链，因此独立本体必须保证 **code 稳定、不复用、不改义**。

---

## 4. 规则路径的输入链（以商机 V3 / 共同问题为例）

### 4.1 装配前的本体校验门

`opportunity_v2.load_config()`（`:254-287`）：

1. 按 mtime 缓存（`_CONFIG_CACHE`）；
2. `config["version"] == RULES_VERSION`，否则 `OpportunityV2Unavailable("商机 V3 运行配置版本不匹配")`；
3. 若 `source.path` 存在，校验作者工作簿哈希；
4. `links` 引用完整性（风险/根因/建议）；
5. `RK07 → RC09` 唯一性约束。

校验失败 = 整卡不可用（不是降级），这是"本体是输入、不是装饰"最直接的体现。

### 4.2 取数

- 表名/列名一律经 L1 解析（`_table` / `_columns`），代码里不写字面量物理表。
- SQL 一律来自 L2 的 `metrics[*].sql`，只注入 `start_date` / `start_exclusive`，
  观察时点 `observed_at` 单独注入。
- 单位换算来自 L1 的 `targetEnergy`（`nativeUnit`、`unitsPerGwh`），换算失败即报错。
- 行数上限触发时写入 `dataDiagnostics`（"…明细达到行数上限；…规则未判定"），
  **不把截断样本当全量**。

### 4.3 规则判定

`evaluate()` / `metric_values()`（`sales_shipment.py:331` / `:260`）把指标值喂给 `rules`：

- 判定状态四态：`triggered` / `not_triggered` / `not_applicable` / `insufficient`。
- 分级由规则给出的阈值决定，例如 `BR-A01`：`R01<B05 且 R02<B05`，
  ≥15pp 极高 / 10–15 高 / <10 中。
- 阈值缺业务确认时，一律标注"（建议值·待业务确认）"，并最终进入卡片 `limitations`
  （`sales_shipment.py:702`）。

### 4.4 交给模型的本体上下文（逐字段）

只有**不可判定**的条目会发给模型，载荷结构（`opportunity_judgement.py`）：

```
{
  kind, code, name, period,
  rule: {code, name, condition, levelRule},
  ontologyDescription,                     // L4 的 description
  ontology: {
    element: {code, name, description, condition, levelRule,
              objects, method, analysisFocus, ontologyRule},   // :410-418
    metrics: [{code, name, definition[:400],
               rule = formula 或 rule[:300],
               unit, values[]}]                               // :200-227
  },
  data: {observed, missingInputs, programNote}
}
```

三种提示词的边界是硬约束：

| 提示词 | 允许做的事 | 禁止的事 |
| --- | --- | --- |
| `JUDGE_PROMPT`（`:65-73`） | 返回 `established/level/reason` | 缺输入不等于"未命中"，必须返回 `null` |
| `INFER_PROMPT`（`:76-88`） | 风险 + 本体根因 + 本轮指标 → ≤3 条根因 | 根因 `description` 必须以「待核实」开头 |
| `SEMANTIC_PROMPT`（`:91-99`） | 仅改 `description`，用本体术语 | 数字与单位必须原样保留，≤160 字 |

模型上下文里**没有**"上一轮对话""其他环节数据""目标值"等，Agent 不跨界喂料。

### 4.5 模型返回的复核

- 数字一致性：`_numbers(candidate) == _numbers(original)` 才保留模型改写，
  否则 `semanticControl="kept"`（`:140-187`）。
- 长度、枚举（`极高/高/中/低`）、`established` 宽松布尔解析（`:230-239`）。
- `established is False` **且** `missingInputs` 非空 → 强制降级为 `null`，
  原因写"判定所需数据缺失（…），按无法判定处理"（`:298-323`）。
- 调用失败：**报在该条目上并跳过**，不整卡失败、不做第二轮校验
  （`_status_label`：`判断失败，已跳过` / `待补数据，未推理` / `模型推理（本体根因未命中）` / `模型未能推理` / `未评估`）。

---

## 5. Agent 输出

### 5.1 规则路径的卡片结果（`opportunity_v2.py:3044-3080`、`sales_shipment.py:704`）

```
summary / businessSummary
findings[]              // 风险事实：id, kind="risk_fact", title, description,
                        //   riskCode, riskLevel, decidedBy, metricCodes, evidenceIds,
                        //   riskDomain, riskTotalCount
causes[]                // 根因：causeCode, kind=verified|hypothesis, stage,
                        //   status=supported|hypothesis, findingIds, riskCodes,
                        //   evidenceIds, missingEvidence
analysisDimensions[]    // 卡片"分析维度"段，= causes 加 id
recommendations[]       // adviceCode, actionType, action, detail, object, ownerRole,
                        //   deadline/deadlineType/deadlineDays, targetValue, acceptance,
                        //   tracking, priority, causeIds, riskCodes, evidenceIds,
                        //   decidedBy="rule", ownerConfirmed=false, deadlineConfirmed=false
limitations[]           // ≤10
caliberNotes[]          // ≤12
dataDiagnostics[]       // ≤12
riskTotalCount / riskCodes / riskLevels / riskCandidateCount
analysedRiskCount / includedRiskCount
riskAssessments[]       // 每个风险的判定留痕：code, name, rule, condition, ruleStatus,
                        //   include, assessmentSource, classification ∈
                        //   confirmed|not_applicable|insufficient, description,
                        //   metricCodes, evidenceIds, observed, missingEvidence
excludedRiskCodes / modelExcludedRiskCodes
ontologyVersion / ontologyTrace / sourceConfigDigest / measurementDate
queryCatalog[]
analysisAssembly = {cardWriter:"rules", modelContract:"item-judgement-v1",
                    modelCalls, modelFailures}
```

附带 `ontologyJudgement`（`:654-661`）：
`risks[] / causes[] / advice[] / modelCalls / inferenceCalls / failures[]`，
前端"本体判定明细"直接消费它（`shared.js:705-713`，`命中 x/y`）。

`ontologyTrace`（`:3591-3613`）把**本次真正用到的本体全集**回写到结果里：
`ontology`、`version`、`digest[:12]`、`links`、`metrics[]`、`risks[]`、`causes[]`、
`advice[]`、`rules[]`——这是本体独立化后"审计凭据"的现成形状。

### 5.2 模型路径的卡片结果（`cockpit-cards-v1`）

契约常量：`cards.py:12-13` `CONTRACT='cockpit-cards-v1'`、`TOOL='CockpitDeliverCards'`。

```
summary            // 1–240 字符，纯文本单段，禁 Markdown
causes[]           // ≤4, CardCause, 需 findingIds 关联本卡风险
analysisDimensions[] // ≤4, stage ∈ overview|opportunity|quotation|bid|contract|order|shipment
recommendations[]  // ≤4, actionType ∈ investigation|remediation
findings[]         // ≤4, kind="risk_fact", metricCodes 1–12
limitations[]      // 1–10
```

校验（`agent.validate_result`，`:63`；`cards.py:168`）：

- `extra="forbid"` 的严格 Pydantic 模型；
- 证据子集：每个 `finding.evidenceIds ⊆ 已查询集合`，否则
  `"风险发现引用未查询或不存在的证据"`；
- 唯一 ID 检查；交付契约与行动契约归一（`delivery.py`）；
- 失败反馈 ≤1200 字回灌模型重试，重试耗尽 → `"分析未能通过证据与结构校验，请重试"`；
- 修复路径：`CockpitRepairCards` 只收 JSON Patch（`draftHash ^[0-9a-f]{12}$`、≤30 条、
  路径 ≤6 段、`parts[0] ∈ {summary,causes,recommendations,findings,analysisDimensions,limitations}`）。

### 5.3 前端渲染面

| 渲染对象 | 数据来源 |
| --- | --- |
| 本体判定明细（`命中 x/y`） | `ontologyJudgement` → `judgementGroups`（`shared.js:187-195`） |
| 卡片主标签（风险/问题） | `primaryLabel`，默认 `'风险'`（`shared.js:~499`）；共同问题卡为 `'问题'` |
| 问题表（`IS01–IS08`、`DQ01–DQ06`） | `findings` + `level` + `description` + 证据 |
| 三段摘要 | `businessSummary`、`riskSummary`/`causeSummary`/`adviceSummary` |
| 建议清单 | `recommendations`（行动、责任角色、期限、验收、跟踪） |
| 限制与口径 | `limitations`、`caliberNotes`、`dataDiagnostics` |

### 5.4 摘要层（`section_summary.py`）

规则路径落定后，模型再写三段摘要（`riskSummary`/`causeSummary`/`adviceSummary`），
**只允许复述同段条目**：数字必须原样出现在同组条目中，不得计算、合并或跨组引用；
≤120 字、单段、无 Markdown；校验不过则整段留空，**不影响卡片本身**。

### 5.5 发布与冻结输出

- `period_publications`：键 = 权限范围 + 期间 + 环节 + 规范化筛选 + 定义版本。
- `annual_releases`（`frozen.py`）：年度发布需 4 位 `period` + 同年度各环节卡 +
  独立 `opportunity-risk`；`validate_release()` 拒绝非 4 位期间 → **月度发布当前不可表示**。
- `card_delivery_state()`（`cards.py:33`）输出
  `status ∈ missing|invalid|complete|limited`、`renderable`、`evidenceCount`、
  `riskFindingCount`、`gaps[]`（`CARD_MISSING`/`CARD_CONTRACT_INVALID`/`ANALYSIS_LIMITED`/
  `EVIDENCE_EMPTY`/`CAUSES_EMPTY`/`ACTION_EMPTY`）。
- `analysis_inventory`：`data_as_of` / `latest_data_as_of` / `next_analysis_at`；
  `GET /api/cockpit/publications/status` 暴露 `analysisPolicy` + `analysisInventory`。

### 5.6 失败与受限输出

四类，均**不得伪造结论**：

1. 本体不可用（版本/哈希/引用/映射不符）→ 整卡不可用，报具体原因。
2. 单项模型判断失败 → 该行 `error`，`statusLabel="判断失败，已跳过"`，计入 `failures`，
   其他行照常。
3. 根因缺数据 → 不推理，输出数据缺口条目 + 补齐后可判定。
4. 证据/结构校验不过 → 受限卡（`limited`），`limitations` 说明缺口，
   不把缺数说明写成经营结论。

### 5.7 追溯字段（本体独立化的验收依据）

`ontologyVersion`、`ontologyTrace.digest`、`sourceConfigDigest`（配置字节 sha256）、
`measurementDate`、`queryCatalog`、`analysisAssembly`、`evidenceIds` / `queryIds`。
任何一条跑过的卡片都能反查到"用了哪版本体、哪条规则、哪次查询、哪个观察时点"。

---

## 6. 本体独立化后的输入契约（建议固化）

若本体作为独立产物对外提供，Agent 侧只需要一个自洽的"本体包"，至少包含：

1. **身份**：`ontology_id`、`version`、`digest`、`source`（文件 + 哈希）、生效期间。
2. **逻辑模型**：实体 → 物理表（含 schema 校验规则）、字段映射、主键与关联。
3. **指标**：`code`、名称、单位、口径定义、公式、SQL、结果列、窗口由谁决定
   （参数化 / 硬编码 / 继承筛选）。
4. **规则**：`code`、原文、触发条件、结果分级、阈值 + **阈值是否已业务确认**的标志位。
5. **判定对象与链路**：风险/根因/建议 + 两级 `links`（含"缺数据阻断推理"这类策略）。
6. **覆盖与修正**：`businessCorrections`、`excluded`、`overrides`、`riskAssessments` 的纳入/排除。
7. **查询能力签名**：可用指标×维度组合、过滤契约；月度等新粒度必须走签名变更。
8. **运行契约**：期间粒度、快照日、观察时点、发布口径（年/月是否可表示）。

> 现有 `ontologyTrace` 已经接近这个"本体包"的运行时快照，可以直接作为独立接口的雏形。

---

## 7. 目前沉淀在代码里的隐性本体契约（独立化必须迁出）

以下内容**属于本体语义，但当前写在 Python 里**，换本体或换客户时不改代码就会错：

| 项 | 位置 | 为什么必须迁出 |
| --- | --- | --- |
| 版本号 | `opportunity_v2.RULES_VERSION="opportunity-v3-rules-11"`（`:43`） | 版本是本体属性，不应与代码常量绑死 |
| 层级排序 | `_LEVEL_RANK = {极高:0,高:1,中:2,低:3}`（`opportunity_judgement.py:35`、`opportunity_v2.py:45`） | 分级语义属于本体 |
| 环节归属 | `_CAUSE_STAGE`（`opportunity_v2.py:46`） | 根因 → 环节是本体结构 |
| 类型标签 | `KIND_LABELS`（`opportunity_judgement.py:32`） | 风险/问题/根因/建议/推理的命名 |
| 建议动作类型 | `_advice_action_type()`（`opportunity_v2.py:3581`） | `investigation/remediation/pending` 是业务语义 |
| 核心指标集 | `sales_shipment.CORE_METRICS=("B01","B02","B03","B04")`（`:38`） | DQ01/DQ02 的"是否核心"应由本体声明 |
| 客户分级映射 | `STRATEGIC_LEVELS={"1":"战略大客户","2":"重要大客户"}`（`:39`） | 分级枚举属本体 |
| 阈值缺省值 | `params["IS06"].get("below", 0.8)` 等十余处 | **本体没给值时用代码默认值判定**，等于本体偷偷失效（风险最高） |
| 阶段周期分档 | `opportunity_v2.py:2263-2269`（R12–R17、RK11、RC10/RC11 的可用性判断） | 分档指标集与"缺失≠未命中"策略应本体声明 |
| 排除逻辑 | `excluded.metrics = R11 / S03` 的追加规则（`:3153-3156`） | 排除与替代记录属本体 |
| 投标关联规则 | `RK07 → RC09` 唯一性硬校验 | 关联约束应来自 `links` 自身 |
| 合同语义术语表 | `business_presentation.normalize_business_terms()` 的替换表 | 术语归一属本体词典 |

其中**阈值缺省值**是最容易被忽视的：配置里缺一个 key，代码不会报错，而是用默认阈值给出
"高/中"结论——本体看似在用，实际判定依据不是本体。独立化时建议把"阈值必须显式、
缺失即 `insufficient`"作为硬约束。

---

## 8. 缺口与待确认

### 8.1 期间与发布

- **月度不可发布**：`validate_release()` 只接受 4 位期间，月度卡可算但无法进入正式发布记录。
- **月度无口径**：107 个平台指标中**零个月度指标**；月度只有维度 `YWLN_D001` 与
  `new_month1..12` 这类原始列。"月度 = 年度 ÷ 12"没有任何本体定义。
- **月粒度两套窗口**：AP 注册查询随期间变；卡片自带 SQL 窗口硬编码 → 页面月份筛选对该卡无效。
- **历史月份不可重建**：无版本历史，as-of 指标只有当前快照月可信；过去月份只能做按日期的流水视图。

### 8.2 阈值

三处参数仍为 NULL 待业务确认：`forecast_effective_statecode`、
`target_amount_yuan_per_source_unit`；另有 B01 目标电量映射、C02、C04 等口径缺口
（`sales-shipment/config.json` 头部 notes 4–6）。所有"建议值"必须在卡片上可见。

### 8.3 两个不对称点

1. **规则路径 vs 模型路径**：模型路径拿不到 `rules` 原文，只拿到自然语言约束，
   所以同一本体在两条路径下的"判定严格度"不同。
2. **本体在两条路径的可见度**：规则路径回写 `ontologyTrace`（完整本体快照），
   模型路径只回写 `cardContract` 与证据 ID，本体追溯较弱。

### 8.4 本体平台与 cockpit 的归属

本体建模/语义映射/表达式转译在 `eimosp-ontology-agent`（端口 47313 为唯一对外入口，
`/api/ontology-agent/modeling/*`），cockpit 这一侧是**消费者**。
若要"本体独立"，需要明确：本体包的发布节奏、版本兼容策略（`RULES_VERSION` 如何跟随）、
以及 cockpit 侧校验门（哈希 + 引用完整性）是否改由本体服务提供。

---

## 附录 A 字段速查（本体 → Agent）

| 本体侧 | Agent 侧消费点 |
| --- | --- |
| `version` / `source` | `load_config` 校验门；`sourceConfigDigest` |
| `logicalEntities` / `fields` | `_table()` / `_columns()` → SQL 生成 |
| `metrics[*].sql` / `parameters` | AP 取数（`start_date`、`start_exclusive`、`observed_at`） |
| `metrics[*].definition/formula/unit` | 模型上下文 `_metric_context()` |
| `rules[*].description/trigger/result` | 判定执行；`rule_text()` 进提示词 |
| `risks` / `causes` / `advice` | 卡片行集合、`judgementGroups`、`riskAssessments` |
| `links` | 根因候选、建议候选、`causeIds`/`riskCodes` 关联 |
| `issues` 阈值 | `IS01–IS08`、`DQ01–DQ06` 分级 |
| `overrides.targetEnergy` | 电量单位换算（失败即报错） |
| `excluded` / `businessCorrections` | 替代记录与口径修订 |
| `ap-query-capabilities.json` | `supported_entries()` / `implemented_stage_requests()` |
| `periods.*` | 期间归一、快照日、默认期间、发布口径 |

## 附录 B 只读依据

- `bi_agent/cockpit/opportunity_judgement.py`（713 行，完整读取）
- `bi_agent/cockpit/opportunity_v2.py`（3857 行，`load_config` / `_table` / `_columns` /
  `_ontology_trace` / 结果组装 / 阶段分档段）
- `bi_agent/cockpit/sales_shipment.py`（735 行，`collect` / `metric_values` / `evaluate` /
  `build_card`）
- `bi_agent/cockpit/agent.py`（152 行，完整读取）、`cards.py`、`delivery.py`、
  `main_service.py`、`section_summary.py`、`business_presentation.py`、
  `combined.py`、`frozen.py`、`refresh.py`、`router.py`、`periods.py`、
  `query_capabilities.py`
- `bi_agent/cockpit/assets/opportunity-v3/config.json`、
  `bi_agent/cockpit/assets/sales-shipment/config.json`、
  `bi_agent/cockpit/assets/ap-query-capabilities.json`
- `bi_agent/web/static/cockpit/insight-components/{shared.js,sales-shipment-issues/index.js}`
- `docs/亿纬锂能/bp_local/bp_local_核对报告_20261112.md`、
  `docs/亿纬锂能/商机获取节点V3_25指标_统一查询_2025全年.sql`
- `docs/specs/cockpit-period-cache-and-merge-queue.md`、`cockpit-opportunity-v3-rules.md`

> 本文只做梳理与判断，未修改任何代码、配置或测试；文中"缺口"均为现状描述，不是缺陷结论。