"""Deterministic threshold rules loaded from the four EVE workbooks.

Every function in this module is one V1.6 risk rule.  Where the workbook's
``规则表达式`` / ``阈值参数`` is machine readable the boundaries are parsed from
the workbook, so a changed cell cannot silently drift away from this code.
Rules whose ontology expression is still prose only verify that the expected
threshold tokens exist in the workbook; the level semantics come from the
matching V1.6 requirement row and are covered by boundary tests.
"""
from __future__ import annotations

import re
from decimal import Decimal

from .component_workbooks import WorkbookDefinitions

LEVEL_LABELS = {
    1: "L1（低）",
    2: "L2（中）",
    3: "L3（高）",
    4: "L4（重大）",
}
LEVEL_VERDICTS = {1: "达标", 2: "预警", 3: "预警", 4: "恶化"}

# Inclusive lower bound for every higher band except the top band, whose V1.6
# wording is explicit ("＞40%" / "＞50%" / "＞20%" / "＞8%").  Exact boundary
# choices are called out in docs/specs/chuxiaoce-v16-component-publisher.md.


def level_label(level: int | None) -> str:
    return LEVEL_LABELS[level] if level in LEVEL_LABELS else "待评估"


def verdict(level: int | None) -> str:
    return LEVEL_VERDICTS.get(level, "待评估") if level is not None else "待评估"


def _rule_text(definitions: WorkbookDefinitions, code: str) -> str:
    row = definitions.rules.get(code)
    if not row:
        raise ValueError(f"本体缺少规则 {code}")
    text = row.get("规则表达式")
    if not isinstance(text, str) or not text.strip():
        raise ValueError(f"本体规则 {code} 缺少可执行口径")
    return re.sub(r"\s+", "", text)


def _combined_text(definitions: WorkbookDefinitions, code: str) -> str:
    row = definitions.rules.get(code)
    if not row:
        raise ValueError(f"本体缺少规则 {code}")
    values = [str(row.get(key) or "") for key in (
        "规则描述", "触发条件", "判断或结果", "规则表达式", "阈值参数", "严重级别",
    )]
    return re.sub(r"\s+", "", " ".join(values))


def _require_tokens(definitions: WorkbookDefinitions, code: str, tokens: tuple[str, ...]) -> None:
    text = _combined_text(definitions, code)
    missing = [token for token in tokens if token not in text]
    if missing:
        raise ValueError(f"本体规则 {code} 阈值口径与 V1.6 不一致：缺少 {'、'.join(missing)}")


def _require_requirement_tokens(
    definitions: WorkbookDefinitions, code: str, tokens: tuple[str, ...],
) -> None:
    rows = [
        row for row in definitions.requirements
        if str(row.get("卡片编码") or "").strip() == code
    ]
    if not rows:
        raise ValueError(f"分析需求缺少编码 {code}")
    text = re.sub(r"\s+", "", " ".join(
        str(row.get(column) or "")
        for row in rows
        for column in ("触发条件", "风险等级映射", "阈值", "AI 分析方向")
    ))
    missing = [token for token in tokens if token not in text]
    if missing:
        raise ValueError(
            f"V1.6 需求 {code} 阈值口径与已实现分档不一致：缺少 {'、'.join(missing)}"
        )


# ---------------------------------------------------------------------------
# Growth / coverage / launch / customer


def coverage_boundaries(definitions: WorkbookDefinitions) -> tuple[Decimal, Decimal, Decimal]:
    formula = _rule_text(definitions, "R017")
    groups = re.fullmatch(
        r"L1覆盖率≥([0-9.]+)%／L2([0-9.]+)%≤覆盖率＜([0-9.]+)%／"
        r"L3([0-9.]+)%≤覆盖率＜([0-9.]+)%／L4覆盖率＜([0-9.]+)%",
        _rule_text(definitions, "R054"),
    )
    if "商机预测电量÷年度出货量目标×100%" not in formula or groups is None:
        raise ValueError("R017/R054 与已实现的覆盖率公式或分档格式不一致")
    high, middle, next_high, low, next_middle, next_low = map(Decimal, groups.groups())
    if (high, middle, low) != (next_high, next_middle, next_low) or not high > middle > low >= 0:
        raise ValueError("R054 风险分档不能连续覆盖")
    return high, middle, low


def grade_coverage(definitions: WorkbookDefinitions, coverage: Decimal | None) -> int | None:
    if coverage is None:
        return None
    high, middle, low = coverage_boundaries(definitions)
    return 4 - sum(coverage >= boundary for boundary in (high, middle, low))


def grade_customer_counts(definitions: WorkbookDefinitions, counts: list[int]) -> int | None:
    if not counts:
        return None
    _require_tokens(definitions, "R057", ("0家", "1—2家", "3—5家", "超过5家"))
    worst = 1
    for count in counts:
        if count > 5:
            level = 4
        elif count >= 3:
            level = 3
        elif count >= 1:
            level = 2
        else:
            level = 1
        worst = max(worst, level)
    return worst


def grade_launch_key_product(definitions: WorkbookDefinitions, share_pct: Decimal) -> int:
    _require_tokens(definitions, "R058", ("80%", "50%", "40%"))
    if share_pct >= 80:
        return 1
    if share_pct >= 50:
        return 2
    if share_pct >= 40:
        return 3
    return 4


# ---------------------------------------------------------------------------
# Conversion


def stage_boundaries(definitions: WorkbookDefinitions) -> dict[str, Decimal]:
    text = _combined_text(definitions, "R025")
    groups = re.search(
        r"商机获取(\d+(?:\.\d+)?)天[，,、]?技术交流(\d+(?:\.\d+)?)天[，,、]?"
        r"方案推动(\d+(?:\.\d+)?)天[，,、]?合同签订(\d+(?:\.\d+)?)天", text,
    )
    if groups is None:
        raise ValueError("R025 阶段时限口径与已实现的解析格式不一致")
    acquire, tech, solution, contract = map(Decimal, groups.groups())
    if tuple(map(Decimal, (39, 7, 24, 27))) != (acquire, tech, solution, contract):
        raise ValueError("R025 阶段时限与 V1.6 不一致")
    quote_text = _combined_text(definitions, "R027")
    quote_groups = re.search(r"(\d+(?:\.\d+)?)天[；;](\d+(?:\.\d+)?)天", quote_text)
    if quote_groups is None:
        raise ValueError("R027 报价时限口径与已实现的解析格式不一致")
    quote, severe_quote = map(Decimal, quote_groups.groups())
    if (quote, severe_quote) != (Decimal(7), Decimal("10.5")):
        raise ValueError("R027 报价时效阈值与 V1.6 不一致")
    return {
        "acquire": acquire,
        "tech": tech,
        "solution": solution,
        "contract": contract,
        "quote": quote,
        "severe_factor": Decimal("1.5"),
    }


def grade_conversion_cycle(
    definitions: WorkbookDefinitions,
    current: Decimal | None,
    previous: Decimal | None,
) -> tuple[int | None, Decimal | None]:
    if current is None or previous is None or previous <= 0:
        return None, None
    _require_tokens(definitions, "R055", ("5%", "15%"))
    change = (current / previous - 1) * 100
    if current <= previous:
        return 1, change
    if change < 5:
        return 2, change
    if change <= 15:
        return 3, change
    return 4, change


def grade_stage_overdue(
    definitions: WorkbookDefinitions,
    overdue_pct: Decimal | None,
    severe_pct: Decimal | None,
) -> int | None:
    if overdue_pct is None or severe_pct is None:
        return None
    _require_tokens(definitions, "R059", ("20", "30", "40", "50"))

    def band(value: Decimal, severe_limit: Decimal) -> int:
        if value < 20:
            return 1
        if value < 30:
            return 2
        if value <= (severe_limit if severe_limit != 40 else 40):
            return 3
        return 4

    # Overdue: <20 L1, [20,30) L2, [30,40] L3, >40 L4.
    # Severe:  <20 L1, [20,30) L2, [30,50] L3, >50 L4.
    overdue_level = band(overdue_pct, Decimal(40))
    severe_level = band(severe_pct, Decimal(50))
    return max(overdue_level, severe_level)


def grade_contract_level() -> None:
    # V1.6 / R030 explicitly leaves the whole-card L1-L4 bands for business
    # confirmation; never fabricate a level.
    return None


def grade_bid(
    definitions: WorkbookDefinitions,
    win_rate_pct: Decimal | None,
    yoy_change_pp: Decimal | None,
) -> int | None:
    if win_rate_pct is None:
        return None
    _require_tokens(definitions, "R060", ("50%", "10", "20"))
    if win_rate_pct >= 50 and (yoy_change_pp is None or yoy_change_pp >= 0):
        return 1
    level = 1
    if win_rate_pct < 50:
        level = max(level, 2)
    if yoy_change_pp is not None and yoy_change_pp < 0:
        decline = -yoy_change_pp
        if decline > 20:
            level = max(level, 4)
        elif decline >= 10:
            level = max(level, 3)
        elif decline > 0:
            level = max(level, 2)
    return level


# ---------------------------------------------------------------------------
# Targets / pricing / structure / coordination / delivery / market


def grade_target_attainment(definitions: WorkbookDefinitions, attainment_pct: Decimal | None) -> int | None:
    if attainment_pct is None:
        return None
    _require_tokens(definitions, "R012", ("100%", "95%", "85%"))
    if attainment_pct >= 100:
        return 1
    if attainment_pct >= 95:
        return 2
    if attainment_pct >= 85:
        return 3
    return 4


def grade_asp_decline(definitions: WorkbookDefinitions, decline_pct: Decimal | None) -> int | None:
    if decline_pct is None:
        return None
    _require_tokens(definitions, "R083", ("5%", "10%", "20%"))
    decline = max(decline_pct, Decimal(0))
    if decline < 5:
        return 1
    if decline < 10:
        return 2
    if decline <= 20:
        return 3
    return 4


def grade_red_zone_share(definitions: WorkbookDefinitions, share_pct: Decimal | None) -> int | None:
    if share_pct is None:
        return None
    _require_tokens(definitions, "R084", ("5%", "10%", "20%"))
    share = max(share_pct, Decimal(0))
    if share < 5:
        return 1
    if share < 10:
        return 2
    if share <= 20:
        return 3
    return 4


def grade_structure_change(definitions: WorkbookDefinitions, change_pp: Decimal | None) -> int | None:
    if change_pp is None:
        return None
    _require_tokens(definitions, "R085", ("2%", "5%", "8%"))
    change = abs(change_pp)
    if change < 2:
        return 1
    if change < 5:
        return 2
    if change <= 8:
        return 3
    return 4


def grade_coordination(definitions: WorkbookDefinitions, ratio_pct: Decimal | None) -> int | None:
    if ratio_pct is None:
        return None
    _require_tokens(definitions, "R080", ("0.5%", "1%", "3%"))
    ratio = max(ratio_pct, Decimal(0))
    if ratio < Decimal("0.5"):
        return 1
    if ratio < 1:
        return 2
    if ratio <= 3:
        return 3
    return 4


def grade_plan_deviation(definitions: WorkbookDefinitions, deviation_pct: Decimal | None) -> int | None:
    if deviation_pct is None or "R086" not in definitions.rules:
        return None
    _require_tokens(definitions, "R086", ("1%", "3%", "5%"))
    deviation = abs(deviation_pct)
    if deviation < 1:
        return 1
    if deviation < 3:
        return 2
    if deviation <= 5:
        return 3
    return 4


def revenue_boundaries(definitions: WorkbookDefinitions) -> tuple[Decimal, Decimal, Decimal]:
    rule = _rule_text(definitions, "R081")
    groups = re.search(
        r"0≤p<([0-9.]+)→L1；([0-9.]+)≤p<([0-9.]+)→L2；"
        r"([0-9.]+)≤p≤([0-9.]+)→L3；p>([0-9.]+)→L4",
        rule,
    )
    if groups is None or "未按计划出货金额÷同期累计销售额实绩×100%" not in rule:
        raise ValueError("R081 与已实现的待确认收入分档格式不一致")
    low, next_low, middle, next_middle, high, next_high = map(Decimal, groups.groups())
    if (low, middle, high) != (next_low, next_middle, next_high) or not 0 < low < middle < high:
        raise ValueError("R081 风险分档不能连续覆盖")
    if "观察日−计划出货日" not in _rule_text(definitions, "R043"):
        raise ValueError("R043 已改变滞留天数口径")
    plan = _rule_text(definitions, "R073")
    if not all(part in plan for part in ("出货实绩金额−销售目标金额", "max(−Δ,0)", "max(Δ,0)")):
        raise ValueError("R073 已改变计划偏差取数口径")
    return low, middle, high


def grade_revenue(definitions: WorkbookDefinitions, ratio_pct: Decimal | None) -> int | None:
    if ratio_pct is None:
        return None
    low, middle, high = revenue_boundaries(definitions)
    return 1 + sum((ratio_pct >= low, ratio_pct >= middle, ratio_pct > high))


def grade_region_market_growth(
    definitions: WorkbookDefinitions,
    region_growth_pct: Decimal | None,
    global_growth_pct: Decimal | None,
) -> tuple[int | None, Decimal | None]:
    if region_growth_pct is None or global_growth_pct is None:
        return None, None
    _require_rule_present(definitions, "R090")
    _require_requirement_tokens(definitions, "HOME-01", ("5%", "10%"))
    diff = global_growth_pct - region_growth_pct
    if diff <= 0:
        return 1, diff
    if diff < 5:
        return 2, diff
    if diff <= 10:
        return 3, diff
    return 4, diff


def grade_market_share(
    definitions: WorkbookDefinitions,
    share_change_pp: Decimal | None,
    gap_widened: bool,
) -> int | None:
    if share_change_pp is None:
        return None
    _require_rule_present(definitions, "R091")
    _require_requirement_tokens(definitions, "HOME-01", ("1%", "3%"))
    drop = max(-share_change_pp, Decimal(0))
    if drop == 0 and not gap_widened:
        level = 1
    elif drop < 1:
        level = 2 if (drop > 0 or gap_widened) else 1
    elif drop <= 3:
        level = 3
    else:
        level = 4
    if gap_widened and drop == 0:
        level = max(level, 2)
    return level


def grade_global_market(
    definitions: WorkbookDefinitions,
    growth_slowdown_pp: Decimal | None,
    share_drop_pp: Decimal | None,
    rank_dropped: bool,
) -> int | None:
    if growth_slowdown_pp is None and share_drop_pp is None and not rank_dropped:
        return None
    _require_rule_present(definitions, "R089")
    _require_requirement_tokens(definitions, "HOME-01", ("2%", "5%", "1%", "3%"))
    levels: list[int] = []
    if growth_slowdown_pp is not None:
        if growth_slowdown_pp < 2:
            levels.append(1)
        elif growth_slowdown_pp <= 5:
            levels.append(3 if growth_slowdown_pp >= 2 else 2)
        else:
            levels.append(4)
        # Requirement L2: 放缓＜2% triggers L2 when positive; a non-positive
        # slowdown (accelerating) is L1 on this axis.
        if 0 < growth_slowdown_pp < 2:
            levels[-1] = 2
    if share_drop_pp is not None:
        if share_drop_pp <= 0:
            levels.append(1)
        elif share_drop_pp < 1:
            levels.append(2)
        elif share_drop_pp <= 3:
            levels.append(3)
        else:
            levels.append(4)
    if rank_dropped:
        levels.append(4)
    return max(levels) if levels else None


def _require_rule_present(definitions: WorkbookDefinitions, code: str) -> None:
    row = definitions.rules.get(code)
    if not row or not str(row.get("规则表达式") or "").strip():
        raise ValueError(f"本体缺少规则 {code}")
