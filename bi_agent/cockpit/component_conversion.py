"""HOME-02 conversion risk cards and OPP-03 conversion analysis facts."""
from __future__ import annotations

from decimal import Decimal

from .component_evidence import (
    STAGE_LABELS, ComponentEvidence, ConversionEvidence, StageStats,
)
from .component_format import cell, normalize_reason, pct, reason_hints, table
from .component_rules import (
    grade_bid, grade_contract_level, grade_conversion_cycle, grade_stage_overdue,
    level_label, stage_boundaries, verdict,
)
from .component_workbooks import WorkbookDefinitions

INSIGHT_IDS = {
    "acquire": ("opp-acquire", "【商机获取】"),
    "tech": ("tech-exchange", "【技术交流】"),
    "quote": ("quote", "【报价】"),
    "solution": ("solution-push", "【方案推动】"),
    "bid": ("bid", "【投标】"),
    "contract": ("contract-sign", "【合同签订】"),
}
INSIGHT_ORDER = ("acquire", "tech", "quote", "solution", "bid", "contract")
DETAIL_ORDER = ("acquire", "tech", "solution", "quote", "bid", "contract")
LOSS_ORDER = ("acquire", "tech", "quote", "solution", "contract", "delivery", "bid")
RISK_FOR_STAGE = {
    "acquire": "F007", "tech": "F008", "quote": "F010",
    "solution": "F009", "bid": "F011", "contract": "F012",
}


def _days(value: Decimal | None) -> str:
    if value is None:
        return "—"
    return f"{value:.1f}".rstrip("0").rstrip(".") + " 天"


def _top_customers(stats: StageStats | None, limit: int = 3) -> str:
    if stats is None or not stats.top_customers:
        return "—"
    rows = sorted(stats.top_customers, key=lambda row: (-row.gwh, row.customer))[:limit]
    return "、".join(f"{row.customer}（{row.gwh:.2f} GWh）" for row in rows)


def _step_analysis(
    stats: StageStats,
    definitions: WorkbookDefinitions,
    risk_code: str,
    *,
    include_contract: bool = False,
) -> tuple[str, str]:
    """Return (risk/step facts, root cause sentence) for one stage."""
    unfinished = stats.unfinished_gwh
    parts: list[str] = []
    if include_contract:
        ranked_steps = sorted(
            stats.top10_steps, key=lambda row: (-row.count, row.name),
        )
        if ranked_steps:
            parts.append(
                "总滞留天数 TOP10 商机当前滞留环节："
                + "、".join(f"{row.name}（{row.count} 个）" for row in ranked_steps)
                + f"；最集中环节：{ranked_steps[0].name}"
                + (f"，其次：{ranked_steps[1].name}" if len(ranked_steps) > 1 else "")
                + "。"
            )
        else:
            parts.append("缺少总滞留天数 TOP10 的当前滞留环节明细。")
    else:
        if stats.steps:
            longest = max(
                (step for step in stats.steps if step.max_days is not None),
                key=lambda step: (step.max_days or 0, step.name),
                default=None,
            )
            concentrated = sorted(
                stats.steps, key=lambda step: (-step.pending_gwh, step.name),
            )[0]
            if longest is not None:
                parts.append(f"本阶段最长滞留环节：{longest.name}（{longest.max_days} 天）")
            share = pct(concentrated.pending_gwh, unfinished)
            share_text = (
                f"，占本阶段未完成 {unfinished:.2f} GWh 的 {share:.1f}%"
                f"{'（超过 50%）' if share is not None and share > 50 else ''}"
                if share is not None else ""
            )
            parts.append(
                f"未完成集中环节：{concentrated.name} 涉及 {concentrated.pending_gwh:.2f} GWh{share_text}"
            )
        else:
            parts.append("缺少环节办理明细，无法定位最长滞留环节")
    customers = _top_customers(stats)
    if customers != "—":
        parts.append(f"受影响客户 TOP3：{customers}")
    hints = reason_hints(definitions, [risk_code])
    if hints:
        parts.append(f"待核实根因方向：{hints}")
    return "；".join(parts) + "。", _top_customers(stats)


def _stage_result(
    stats: StageStats,
    definitions: WorkbookDefinitions,
    limits: dict,
    bids,
) -> dict:
    stage = stats.stage
    risk_code = RISK_FOR_STAGE[stage]
    label = STAGE_LABELS[stage]
    unfinished = stats.unfinished_gwh
    overdue_pct = pct(stats.overdue_gwh, unfinished)
    severe_pct = pct(stats.severe_gwh, unfinished)
    level: int | None = None
    risk = ""
    root = ""
    if stage == "bid":
        win_rate = bids.computed_win_rate if bids else None
        yoy = bids.win_rate_yoy_pp if bids else None
        level = grade_bid(definitions, win_rate, yoy) if (definitions and bids) else None
        if bids is None:
            risk = "缺少投标结果及项目数证据，中标率待评估。"
            root = "暂无投标原因备注证据。"
        else:
            compare = "低于" if (win_rate is not None and win_rate < 50) else "不低于"
            risk = (
                f"本年度中标率 {win_rate:.1f}%（{compare} 50% 建议值），同比 "
                + (f"{yoy:+.1f} 个百分点" if yoy is not None else "待评估")
                + f"；丢标 {bids.losses} 个项目/{bids.lost_gwh:.2f} GWh，"
                + f"弃标 {bids.abandons} 个项目/{bids.abandoned_gwh:.2f} GWh。"
            )
            root_parts = []
            if bids.loss_reasons:
                root_parts.append("主要丢标原因：" + "、".join(bids.loss_reasons))
            if bids.priority_projects:
                root_parts.append("优先复盘项目：" + "、".join(bids.priority_projects))
            if not root_parts:
                root_parts.append("项目备注记录缺失，无法归纳主要原因与优先复盘项目")
            hints = reason_hints(definitions, [risk_code])
            if hints:
                root_parts.append(f"待核实根因方向：{hints}")
            root = "；".join(root_parts) + "。"
    else:
        if stage in ("acquire", "tech", "quote", "solution"):
            level = grade_stage_overdue(definitions, overdue_pct, severe_pct)
        elif stage == "contract":
            level = grade_contract_level()
        if stage == "quote":
            risk = (
                f"报价周期超过 {limits['quote']:.0f} 天的商机 {stats.overdue_count} 个，"
                f"涉及 {stats.overdue_gwh:.2f} GWh，最长报价周期 {stats.max_days if stats.max_days is not None else '—'} 天；"
                f"严重超期 {stats.severe_count} 个/{stats.severe_gwh:.2f} GWh。"
            )
            if stats.big_customer_overdue_count or stats.repeat_inquiry_count or stats.reprice_count:
                share = pct(stats.big_customer_overdue_gwh, stats.overdue_gwh)
                root_parts = []
                if stats.big_customer_overdue_count:
                    root_parts.append(
                        f"大客户超期报价 {stats.big_customer_overdue_count} 单，"
                        f"合计 {stats.big_customer_overdue_gwh:.2f} GWh"
                        + (f"，占全部超期报价电量 {share:.1f}%" if share is not None else "")
                    )
                if stats.repeat_inquiry_count:
                    root_parts.append(
                        f"近三个月重复询价的超期报价单 {stats.repeat_inquiry_count} 单"
                        + (f"，当前报价周期 {stats.repeat_inquiry_days}"
                           if stats.repeat_inquiry_days else "")
                    )
                if stats.reprice_count:
                    root_parts.append(
                        f"30 天内改价 3 次及以上 {stats.reprice_count} 个项目，"
                        f"涉及 {stats.reprice_amount_yuan / 100_000_000:.2f} 亿元"
                    )
                root_parts.append(_step_analysis(stats, definitions, risk_code)[0].rstrip("。"))
                hints = reason_hints(definitions, [risk_code])
                if hints:
                    root_parts.append(f"待核实根因方向：{hints}")
                root = "；".join(root_parts) + "。"
            else:
                step_fact, _ = _step_analysis(stats, definitions, risk_code)
                root = step_fact
        elif stage == "contract":
            in_transit = stats.unfinished_count if stats.unfinished_count is not None else "—"
            risk = (
                f"合同签订阶段在途商机 {in_transit} 个（{stats.unfinished_gwh:.2f} GWh），"
                f"其中超期 {stats.overdue_count} 个/{stats.overdue_gwh:.2f} GWh，"
                f"严重超期 {stats.severe_count} 个/{stats.severe_gwh:.2f} GWh，"
                f"最长滞留 {stats.max_days if stats.max_days is not None else '—'} 天。"
                "整卡 L1–L4 分档待业务确认。"
            )
            step_fact, _ = _step_analysis(stats, definitions, risk_code, include_contract=True)
            root = step_fact
        else:
            risk = (
                f"超期未完成 {stats.overdue_gwh:.2f} GWh（涉及 {stats.overdue_count} 个商机）；"
                f"严重超期 {stats.severe_gwh:.2f} GWh（涉及 {stats.severe_count} 个商机），"
                f"最长滞留 {stats.max_days if stats.max_days is not None else '—'} 天。"
            )
            step_fact, _ = _step_analysis(stats, definitions, risk_code)
            root = step_fact
    return {
        "stage": stage,
        "label": label,
        "stats": stats,
        "avg_days": stats.avg_days,
        "overdue_pct": overdue_pct,
        "severe_pct": severe_pct,
        "level": level,
        "levelLabel": level_label(level),
        "risk": risk,
        "rootCause": root,
    }


def _details_row(result: dict) -> dict:
    stage = result["stage"]
    stats = result["stats"]
    if result["stage"] == "contract":
        overdue_text = (
            f"在途 {stats.unfinished_count if stats.unfinished_count is not None else '—'} 个/"
            f"{stats.unfinished_gwh:.2f} GWh，超期 {stats.overdue_count} 个/{stats.overdue_gwh:.2f} GWh，"
            f"严重超期 {stats.severe_count} 个/{stats.severe_gwh:.2f} GWh"
        )
    elif stage == "bid":
        overdue_text = result["risk"]
    elif stage == "quote":
        overdue_text = (
            f"{stats.overdue_gwh:.2f} GWh 报价超过 7 天（{stats.overdue_count} 个商机，"
            f"严重超期 {stats.severe_gwh:.2f} GWh）"
        )
    else:
        overdue_text = (
            f"本阶段未完成 {stats.unfinished_gwh:.2f} GWh，其中 {stats.overdue_gwh:.2f} GWh 超期、"
            f"{stats.severe_gwh:.2f} GWh 严重超期（超期 {stats.overdue_count} 个商机）"
        )
    detail = result["rootCause"]
    return {
        "阶段": result["label"],
        "平均周期": _days(result["avg_days"]),
        "超期情况": overdue_text,
        "详情": detail,
    }


def _loss_table(conversion: ConversionEvidence) -> dict:
    rows_by_stage: dict[str, list] = {}
    for item in conversion.lost or []:
        rows_by_stage.setdefault(item.stage, []).append(item)
    rows = []
    for stage in LOSS_ORDER:
        items = rows_by_stage.get(stage)
        if not items:
            continue
        total = sum((item.gwh for item in items), Decimal(0))
        customer_totals: dict[str, Decimal] = {}
        reason_totals: dict[str, Decimal] = {}
        for item in items:
            customer_totals[item.customer] = customer_totals.get(item.customer, Decimal(0)) + item.gwh
            reason = normalize_reason(item.reason)
            reason_totals[reason] = reason_totals.get(reason, Decimal(0)) + item.gwh
        top_customers = sorted(customer_totals.items(), key=lambda pair: (-pair[1], pair[0]))[:3]
        reasons = sorted(reason_totals.items(), key=lambda pair: (-pair[1], pair[0]))
        row = {
            "丢单时所在阶段": STAGE_LABELS[stage],
            "流失电量": cell(total, "GWh"),
            "详情": "**受影响客户 TOP3** " + "、".join(
                f"{name}（{amount:.2f} GWh）" for name, amount in top_customers
            ),
            "丢单原因": "、".join(
                f"{name}（{(amount * 100 / total if total else Decimal(0)):.1f}%）"
                for name, amount in reasons
            ),
        }
        rows.append(row)
    return table(
        ["丢单时所在阶段", "流失电量", "详情", "丢单原因"],
        {"流失电量"}, rows,
    )


def build_conversion(
    evidence: ComponentEvidence,
    definitions: WorkbookDefinitions,
) -> tuple[list[tuple[str, str, dict, None]], dict]:
    publications: list[tuple[str, str, dict, None]] = []
    conversion = evidence.conversion
    if conversion is None:
        return publications, {}
    limits = stage_boundaries(definitions)
    stage_map = {row.stage: row for row in conversion.stages}
    results: dict[str, dict] = {}
    for stage in INSIGHT_ORDER:
        if stage == "bid":
            if conversion.bids is None:
                continue
            stats = stage_map.get("bid")
            if stats is None:
                # Bid card does not need stage overdue fields; keep statistics
                # available for the conversion detail table with zero placeholders
                # only when no stage row was supplied.
                stats = StageStats(
                    stage="bid", unfinished_gwh=Decimal(0), overdue_gwh=Decimal(0),
                    severe_gwh=Decimal(0), overdue_count=0, severe_count=0,
                )
            result = _stage_result(stats, definitions, limits, conversion.bids)
        else:
            stats = stage_map.get(stage)
            if stats is None:
                continue
            result = _stage_result(stats, definitions, limits, conversion.bids)
        results[stage] = result

    cycle_level, change_pct = grade_conversion_cycle(
        definitions, conversion.current_avg_days, conversion.previous_avg_days,
    )
    severe_total = sum((row.severe_gwh for row in conversion.stages), Decimal(0))
    severe_trigger = severe_total > 0 or bool(conversion.lost)
    if cycle_level is None:
        overall_level = None
    elif cycle_level == 1 and severe_trigger:
        # V1.6: 仅因严重超期触发时，展示风险事实，暂不定级。
        overall_level = None
    else:
        overall_level = cycle_level

    # Worst stage needing intervention: highest defined level, then overdue GWh.
    def stage_priority(item: dict) -> tuple[int, Decimal]:
        level = item["level"] if item["level"] is not None else 0
        return level, item["stats"].overdue_gwh

    worst_stage_result = max(results.values(), key=stage_priority) if results else None
    worst_label = worst_stage_result["label"] if worst_stage_result else "—"
    worst_level = worst_stage_result["level"] if worst_stage_result else None
    worst_overdue = worst_stage_result["stats"].overdue_gwh if worst_stage_result else Decimal(0)

    if conversion.current_avg_days is not None and conversion.previous_avg_days is not None:
        avg_text = (
            f"本期平均转化周期 **{conversion.current_avg_days:.1f} 天**（上年同期 "
            f"{conversion.previous_avg_days:.1f} 天，同比 {change_pct:+.1f}%）"
        )
    else:
        avg_text = "本期或上年同期平均转化周期缺少有效样本，同比待评估"
    summary = (
        f"总体判断：**{verdict(overall_level)}**（{level_label(overall_level)}）。"
        f"{avg_text}；严重超期电量合计 **{severe_total:.2f} GWh**。"
        f"最需干预：{worst_label}（{level_label(worst_level)}，超期未完成 {worst_overdue:.2f} GWh）。"
    )
    publications.append((
        "conversion-summary", "ai-summary-card",
        {"title": "AI 分析 · 平均转化周期", "content": summary}, None,
    ))

    items = []
    for stage in INSIGHT_ORDER:
        result = results.get(stage)
        if result is None:
            continue
        item_id, title = INSIGHT_IDS[stage]
        item = {
            "id": item_id,
            "title": title,
            "levelLabel": result["levelLabel"],
            "confidence": "待评估",
            "risk": result["risk"],
            "rootCause": result["rootCause"],
        }
        if result["level"] is not None:
            item["level"] = result["level"]
        items.append(item)
    publications.append((
        "conversion-insight", "ai-risk-insight-cards", {"items": items}, None,
    ))

    detail_rows = [
        _details_row(results[stage])
        for stage in DETAIL_ORDER if stage in results
    ]
    publications.append((
        "opportunity-conversion-details", "table",
        table(["阶段", "平均周期", "超期情况", "详情"], set(), detail_rows), None,
    ))
    lost_result = None
    if conversion.lost is not None:
        publications.append((
            "opportunity-loss-details", "table", _loss_table(conversion), None,
        ))
        lost_top3 = sorted(conversion.lost, key=lambda item: (-item.gwh, item.opportunity_id))[:3]
        lost_by_stage: dict[str, Decimal] = {}
        for item in conversion.lost:
            lost_by_stage[item.stage] = lost_by_stage.get(item.stage, Decimal(0)) + item.gwh
        lost_stage = max(lost_by_stage.items(), key=lambda pair: (pair[1], pair[0]), default=None)
        lost_result = {
            "top3": lost_top3,
            "by_stage": lost_by_stage,
            "highest_stage": lost_stage,
        }
    unsigned_result = None
    if conversion.unsigned_top is not None:
        ordered = sorted(conversion.unsigned_top, key=lambda item: (-item.gwh, item.opportunity_id))[:10]
        if ordered:
            unsigned_result = {
                "rows": ordered,
                "total_gwh": sum((item.gwh for item in ordered), Decimal(0)),
                "largest": ordered[0],
            }
        else:
            unsigned_result = {"rows": [], "total_gwh": Decimal(0), "largest": None}
    # OPP-03 analysis item (also reused by the node card and OV-01).
    longest_stage = max(
        (row for row in results.values() if row["avg_days"] is not None),
        key=lambda row: (row["avg_days"], row["stage"]),
        default=None,
    )
    severe_stage = max(
        (row for row in results.values()),
        key=lambda row: (row["stats"].severe_gwh, row["stage"]),
        default=None,
    )
    metric_text = (
        f"商机转化订单平均周期 {conversion.current_avg_days:.1f} 天"
        if conversion.current_avg_days is not None else "商机转化订单平均周期待评估"
    )
    if change_pct is not None:
        metric_text += f"（同比 {change_pct:+.1f}%）"
    analysis = []
    stage_detail_parts = []
    if longest_stage:
        stage_detail_parts.append(
            f"{longest_stage['label']}平均 {longest_stage['avg_days']:.1f} 天，为平均周期最长阶段"
        )
    if severe_stage:
        stage_detail_parts.append(
            f"{severe_stage['label']}严重超期 {severe_stage['stats'].severe_gwh:.2f} GWh，为严重超期电量最大阶段"
        )
    if lost_result and lost_result["highest_stage"]:
        stage_name, amount = lost_result["highest_stage"]
        stage_detail_parts.append(f"{STAGE_LABELS[stage_name]}丢单电量最高，为 {amount:.2f} GWh")
    if stage_detail_parts:
        analysis.append({"label": "阶段周期", "detail": "；".join(stage_detail_parts) + "。"})
    if lost_result:
        if lost_result["top3"]:
            top3_text = "、".join(
                f"{item.customer}（{STAGE_LABELS[item.stage]}，{item.gwh:.2f} GWh，"
                f"原因：{normalize_reason(item.reason)}）"
                for item in lost_result["top3"]
            )
            analysis.append({
                "label": "商机流失",
                "detail": f"按预测电量取丢单 TOP3：{top3_text}。",
            })
        else:
            analysis.append({"label": "商机流失", "detail": "本期无丢单商机记录。"})
    else:
        analysis.append({"label": "商机流失", "detail": "缺少丢单商机明细证据。"})
    if unsigned_result and unsigned_result["largest"] is not None:
        largest = unsigned_result["largest"]
        detail = (
            f"未签商机预测电量前 {len(unsigned_result['rows'])} 个合计 "
            f"{unsigned_result['total_gwh']:.2f} GWh；电量最大的客户为 {largest.customer}，"
            f"项目为「{largest.project_name}」（{largest.gwh:.2f} GWh"
            + (f"，已停留 {largest.days} 天" if largest.days is not None else "")
            + "）。"
        )
        analysis.append({"label": "未签商机", "detail": detail})
    else:
        analysis.append({"label": "未签商机", "detail": "缺少未签商机 TOP10 明细证据。"})
    conversion_item = {
        "level": overall_level,
        "levelLabel": level_label(overall_level),
        "metric": metric_text,
        "analysis": analysis,
        "current_avg_days": conversion.current_avg_days,
        "previous_avg_days": conversion.previous_avg_days,
        "change_pct": change_pct,
        "severe_total": severe_total,
    }

    result = {
        "overall_level": overall_level,
        "current_avg_days": conversion.current_avg_days,
        "previous_avg_days": conversion.previous_avg_days,
        "change_pct": change_pct,
        "severe_total": severe_total,
        "stage_results": results,
        "worst_stage": worst_stage_result,
        "bids": conversion.bids,
        "lost": lost_result,
        "unsigned": unsigned_result,
        "item": conversion_item,
    }
    return publications, result
