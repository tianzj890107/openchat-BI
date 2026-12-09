# 规则引擎

规则引擎把本体「业务规则」页中用文字写的规则，落成可执行的**执行脚本**和**输出模版**。
驾驶舱卡片判定风险 / 问题 / 根因时，不再使用写死在 Python 里的判断和文案，而是调用规则引擎中
对应业务规则的脚本和模版。

- 页面：`http://<主机>:<端口>/rule-engine`（与工作台、驾驶舱同一端口；设置了 `APP_ROOT_PATH` 时加前缀）
- 接口：`/api/rule-engine/*`
- 代码：`bi_agent/rule_engine/`，页面：`bi_agent/web/static/rule-engine/`，Agent：`.claude/agents/rule-engine.md`

## 页面能力

| 区域 | 内容 | 可否修改 |
| --- | --- | --- |
| 业务规则属性 | 本体「业务规则」页该行的全部列（规则编码、名称、描述、触发条件、判断或结果、处置动作、类别、关联本体元素） | 只读 |
| 被引用 | 本体中通过「异常判定规则 / 判定规则 / 根因成立规则 / 业务规则」列引用这条规则的风险、问题、根因、指标，以及运行时调用方 | 只读 |
| 执行脚本 | 受限 Python，定义 `judge(ctx)` | 可编辑、校验、保存、恢复内置版本、查看修改历史 |
| 输出模版 | `{{ 表达式 }}`、`{% if %}`、`{% for %}` | 可编辑 |
| 试运行 | 在测试输入（最近一次实际运行输入，或内置样例）上运行，显示状态、等级、输出文字和变量 | 测试输入可临时修改 |
| 下载模版 / 导入模版 | 业务规则页 + 「执行脚本」「输出模版」两列的 Excel | 导入只更新两列 |
| Agent 生成 | 右侧对话框，调用 open-claude 的 `rule-engine` Agent | 草稿需人工应用并保存 |

## 本体目录

页面读取的是 `bi_agent/rule_engine/assets/ontologies/*.json`，由本体工作簿生成（客户镜像不带工作簿）：

```text
python scripts/build_rule_engine_catalog.py
```

| 本体 id | 工作簿 | 运行时调用方 |
| --- | --- | --- |
| `opportunity-v3` | `docs/亿纬锂能/亿纬锂能本体文件_1117.xlsx` | 驾驶舱「商机获取」风险卡：RK01 → BR-A01、RK06 → BR-A06、RK11 → BR-A11 |
| `sales-shipment` | `docs/亿纬锂能/亿纬锂能_本体_销售额出货量共同问题分析_V4.xlsx` | 「销售额／出货量共同问题分析」卡：全部问题（IS01～IS13、DQ01～DQ05）；根因在其规则配置了脚本时 |
| `global-360` | `docs/亿纬锂能/亿纬锂能_流程360全局本体_v2.1元数据对齐版.xlsx` | 暂无：360 智能分析仍由 Agent 依据规则文字判定；这里的脚本可编写、测试、导出 |

本体工作簿更新后重新运行该脚本；规则属性只能在工作簿中修改。

## 执行脚本约定

```python
def judge(ctx):
    value = (ctx["values"].get("O03") or {}).get("value")
    if value is None:
        return {"status": "insufficient", "missing": ["O03"]}
    below = ctx["params"].get("below", 0.8)
    if value < below:
        return {"status": "triggered", "level": "高" if value < ctx["params"].get("highBelow", 0.6) else "中",
                "vars": {"o03": value, "below": below}}
    return {"status": "not_triggered"}
```

返回值：`status`（triggered / not_triggered / insufficient / not_applicable）、`level`（极高 / 高 / 中 / 低 / 空）、
`vars`（给模版）、可选 `codes`、`missing`、`records`、`data`。

沙箱限制：只能定义函数和常量；不允许 import、class、while、try、with、global、`**`、下划线开头的名称；
只能调用字典 / 列表 / 字符串的常用方法；有执行步数上限。可用辅助函数：`num`、`div`、`total`、`power`、`pct`、
`fmt`、`fixed`、`month_span`、`volume_phrase`、`first`、`text`（页面「脚本约定」中有完整说明）。

`ctx` 由调用方准备，同一张卡片的规则结构相同：

- `sales-shipment`：`values`（指标值及分组 / 明细）、`results`（各指标取数状态）、`params`（问题或根因的判定参数）、
  `measured`、`metricNames`、`constants`、`issues`（已判定的问题，根因规则用）、`subject`；
- `opportunity-v3`：每个风险准备自己的输入（RK01：`target`、`coverage`、`gap`；RK06：`summary`；
  RK11：`severeHits`、`severeTotal`、`bands`），并统一带 `thresholds`（来自本体）、`measured`、`subject`。

## 输出模版约定

```text
{% if status == 'triggered' %}
订单履约率 {{ o03|pct }}，低于 {{ below|pct }}。
{% endif %}
```

可用名称：脚本返回的 `vars`，以及 `status`、`level`、`subject`、`missing`、`codes`。过滤器：`f0`～`f4`、`pct`、`pct0`、
`fmt`、`int`、`default`。换行和每行首尾空白会被忽略，输出为一段文字。

## 生效与存储

- **内置版本**：`bi_agent/rule_engine/assets/scripts/<本体>/<规则>.py|.tpl|.json`，是 2026-12-08 从
  `sales_shipment.py`、`opportunity_v2.py` 迁移出的判断与文案（随代码发布）。
- **保存版本**：页面保存、模版导入、应用 Agent 草稿都写入 `<工作目录>/dataset/rule_engine/<本体>.json`
  （可用 `RULE_ENGINE_DIR` 指定目录），优先于内置版本；每次保存追加到 `history/<本体>.jsonl`，不删除。
- 每条规则最近一次实际运行的输入记录在 `inputs/`，供试运行和 Agent 使用。
- 卡片的配置摘要包含全部规则脚本的摘要：保存后下一次卡片刷新即使用新规则，缓存的旧结果会失效。
- 规则无法运行（未配置脚本、脚本出错）时，该问题 / 风险显示为“数据不足”并写明原因，**不会回退到代码中的判断**。

## 模版导入

1. 点击「下载模版」得到当前本体的「业务规则」页，末尾两列为「执行脚本」「输出模版」，已填入当前生效的内容；
   也可以直接在本体工作簿的「业务规则」页末尾加这两列。
2. 修改后点击「导入模版」，先预览：将更新、内容相同、跳过、错误、提示（本体属性与当前本体不一致，已忽略）。
3. 确认后导入；错误行不导入。单元格为空表示保留现有内容，两列都为空的行跳过。

## Agent 生成

- 对话框调用 open-claude 的 `rule-engine` Agent，上下文是**整个本体**（说明、业务规则、指标、风险 / 问题、根因、
  行动建议、链路、流程活动、证据与复检、维度、实体等，长单元格截断）；全局本体超过篇幅的页面以清单列出，
  Agent 用 `RuleOntologySheet` 读取全文。
- 工具：`RuleGet`（规则属性、当前脚本、测试输入及结构）、`RuleOntologySheet`、`RuleTest`、`RuleSubmitDraft`。
- Agent 只能提交草稿；草稿在页面上「应用到编辑器」，试运行确认后由人保存（来源记为 Agent 生成）。

## 部署

- 与主服务同端口，无需单独进程。
- 客户交付面（`bi_agent/web/customer.py`）默认不开放规则引擎；需要时设置 `RULE_ENGINE_CUSTOMER=1`。
  该页面可修改驾驶舱的判定规则，开放前请确认访问控制。
- `dataset/rule_engine/` 是用户编辑的数据，部署和回滚不得覆盖或清空。
