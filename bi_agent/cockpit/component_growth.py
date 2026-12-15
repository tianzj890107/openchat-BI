"""HOME-01 growth risk cards (coverage, market, customer, launch)."""
from __future__ import annotations

import re
from decimal import Decimal
from typing import Callable

from .component_evidence import (
    GROWTH_DIMENSIONS, ComponentEvidence, GrowthEvidence, Interpretation,
)
from .component_format import pct, reason_hints
from .component_market import (
    analyze_market_forecast, analyze_market_shipments, build_market_forecast,
    build_market_share, market_dimension_level,
)
from .component_rules import (
    coverage_boundaries, grade_coverage, grade_launch_key_product, level_label, verdict,
)
from .component_workbooks import WorkbookDefinitions

Interpreter = Callable[[dict], Interpretation]

DIMENSION_LABELS = {
    "market": "市场", "customer": "客户", "opportunity": "商机", "launch": "推新",
}
PUBLICATION_KEYS = (
    "growth-summary", "growth-insight", "market-region-growth", "market-share",
)


def _rule(definitions: WorkbookDefinitions, code: str) -> str:
    expression = definitions.rules.get(code, {}).get("规则表达式")
    if not isinstance(expression, str) or not expression.strip():
        raise ValueError(f"本体规则 {code} 缺少可执行口径")
    return re.sub(r"\s+", "", expression)


def _selection(growth: GrowthEvidence, definitions: WorkbookDefinitions, interpret: Interpreter | None):
    options = {}
    for row in growth.observations:
        risk_code = GROWTH_DIMENSIONS[row.dimension]
        candidates = {}
        for code in row.candidate_causes:
            cause = definitions.causes.get(code, {})
            if risk_code not in re.findall(r"F[0-9]+", str(cause.get("关联风险", ""))):
                raise ValueError(f"候选根因 {code} 未关联风险 {risk_code}")
            candidates[code] = cause["根因名称"]
        options[row.id] = {
            "dimension": row.dimension, "label": row.label, "value": str(row.value),
            "unit": row.unit, "candidate_causes": candidates,
        }
    if interpret is None or not options:
        return Interpretation(observation_ids=list(options)), options
    chosen = Interpretation.model_validate(interpret({
        "card_code": "HOME-01",
        "analysis_directions": definitions.analysis_directions("HOME-01"),
        "observations": options,
    }))
    ids = chosen.observation_ids
    if len(ids) != len(set(ids)) or not set(ids) <= options.keys():
        raise ValueError("Agent 返回重复或未知的证据")
    for evidence_id, causes in chosen.causes.items():
        if evidence_id not in ids or not set(causes) <= options[evidence_id]["candidate_causes"].keys():
            raise ValueError("Agent 返回未受该条证据支持的候选根因")
    return chosen, options


def _market_facts(forecast: dict | None, shipments: dict | None) -> tuple[str, str]:
    risk_parts: list[str] = []
    root_parts: list[str] = []
    if forecast:
        totals = forecast["totals"]
        first, last = forecast["years"][0], forecast["years"][-1]
        risk_parts.append(
            f"全球储能市场规模预计由 {first} 年 {totals[first]:.2f} GWh 增至 "
            f"{last} 年 {totals[last]:.2f} GWh"
        )
        if forecast["global_growth"] is not None:
            risk_parts.append(f"{last} 年增速 {forecast['global_growth']:.1f}%")
        if forecast["slowdown"] is not None:
            if forecast["slowdown"] > 0:
                risk_parts.append(f"较上年增速回落 {forecast['slowdown']:.1f} 个百分点")
            elif forecast["slowdown"] < 0:
                risk_parts.append(f"较上年增速加快 {abs(forecast['slowdown']):.1f} 个百分点")
        below = [
            row for row in forecast["regions"]
            if row["growth"] is not None and row["level"] in (2, 3, 4)
        ]
        if below:
            root_parts.append("分区域规模与增速：" + "、".join(
                f"{row['region']} {row['latest']:.2f} GWh（同比 {row['growth']:.1f}%，"
                f"低于全球均值 {row['diff_to_global']:.1f} 个百分点，{level_label(row['level'])}）"
                for row in below
            ))
        if forecast["product_growth"]:
            root_parts.append("分场景增速：" + "、".join(
                f"{name} {value:.1f}%" for name, value in forecast["product_growth"].items()
            ))
    if shipments:
        eve = shipments.get("eve")
        if eve:
            if eve["latest_share"] is not None:
                risk_parts.append(
                    f"EVE 本月份额 {eve['latest_share']:.2f}%"
                    + (f"（环比 {eve['share_change']:+.2f} 个百分点）"
                       if eve["share_change"] is not None else "")
                )
            if eve["gap_to_top3"] is not None:
                root_parts.append(
                    f"与 TOP3 中其他厂商份额差：{eve['gap_to_top3']:.2f} 个百分点"
                    + (f"（较上月变化 {eve['gap_change']:+.2f}）"
                       if eve["gap_change"] is not None else "")
                )
            if eve["recent_shares"]:
                root_parts.append("最近三个月 EVE 份额：" + "、".join(
                    f"{row['month'][-2:]}月 {row['share']:.1f}%" if row["share"] is not None
                    else f"{row['month'][-2:]}月 —"
                    for row in eve["recent_shares"]
                ))
            if eve["latest_volume"] and eve["previous_volume"]:
                eve_growth = (eve["latest_volume"] / eve["previous_volume"] - 1) * 100
                global_growth = None
                if shipments["months"] and len(shipments["months"]) > 1:
                    prev = shipments["months"][-2]
                    cur = shipments["months"][-1]
                    if prev.global_gwh:
                        global_growth = (cur.global_gwh / prev.global_gwh - 1) * 100
                root_parts.append(
                    f"EVE 出货环比 {eve_growth:+.1f}%"
                    + (f"，全球出货环比 {global_growth:+.1f}%，差 {eve_growth - global_growth:+.1f} 个百分点"
                       if global_growth is not None else "")
                )
        if shipments.get("rising"):
            root_parts.append("份额上升的其他友商：" + "、".join(
                f"{row['vendor']}（" + "→".join(f"{value:.1f}%" for value in row["shares"]) + "）"
                for row in shipments["rising"][:3]
            ))
        top3 = shipments.get("top3") or []
        if top3:
            root_parts.append("累计出货 TOP3：" + "、".join(top3))
    risk = "；".join(risk_parts) + "。" if risk_parts else "暂无对应业务证据。"
    root = "；".join(root_parts) + "。" if root_parts else ""
    return risk, root


def _launch_facts(growth: GrowthEvidence, definitions: WorkbookDefinitions) -> dict:
    launch = growth.launch
    if launch is None:
        return {"available": False, "level": None, "risk": "暂无对应业务证据。", "rootCause": ""}
    total = growth.forecast_gwh
    items = [
        ("系统类", launch.system_gwh, Decimal(20)),
        ("重点产品", launch.key_product_gwh, Decimal(50)),
        ("新产品", launch.new_product_gwh, Decimal(5)),
    ]
    ratios: dict[str, Decimal | None] = {
        label: pct(amount, total) if amount is not None else None
        for label, amount, _ in items
    }
    key_ratio = ratios["重点产品"]
    key_level = grade_launch_key_product(definitions, key_ratio) if key_ratio is not None else None
    triggered: list[str] = []
    undefined: list[str] = []
    for label, _, threshold in items:
        ratio = ratios[label]
        if ratio is not None and ratio < threshold:
            triggered.append(label)
            if label != "重点产品":
                undefined.append(label)
    if not triggered:
        level = key_level if key_ratio is not None else None
    else:
        level = key_level if "重点产品" in triggered else None
        if level is None and key_ratio is not None and not undefined:
            level = key_level
    parts = []
    for label, amount, threshold in items:
        ratio = ratios[label]
        if ratio is None:
            parts.append(f"{label}商机占比暂无数据（建议值≥{threshold:.0f}%）")
        else:
            status = "低于" if ratio < threshold else "达到"
            parts.append(
                f"{label}商机占比 {ratio:.1f}%（{status}建议值 {threshold:.0f}%）"
            )
    risk = "；".join(parts) + "。"
    if triggered:
        risk += f"触发项：{'、'.join(triggered)}。"
        if undefined:
            risk += f"{'、'.join(undefined)}的完整 L1–L4 分档待业务补充，不补造等级。"
    root_parts = [
        f"三项占比分别按同范围全部有效商机预测电量 {total:.2f} GWh 计算（"
        + "、".join(
            f"{label} {ratio:.1f}%" if ratio is not None else f"{label} —"
            for label, ratio in ratios.items()
        ) + "）。"
    ]
    if launch.scope_note:
        root_parts.append(f"涉及范围：{launch.scope_note}。")
    if key_ratio is not None:
        root_parts.append(
            f"重点产品分档阈值：≥80% L1、50%–80% L2、40%–50% L3、<40% L4；"
            f"当前 {key_ratio:.1f}%" + (f"（{level_label(key_level)}）。" if key_level else "。")
        )
    hints = reason_hints(definitions, ["F006"])
    if hints:
        root_parts.append(f"待核实根因方向：{hints}。")
    return {
        "available": True, "level": level, "risk": risk, "rootCause": "".join(root_parts),
        "ratios": ratios, "key_level": key_level, "triggered": triggered,
    }


def _coverage_root_cause(
    growth: GrowthEvidence, definitions: WorkbookDefinitions, viewpoint: str,
) -> str:
    if not growth.coverage_breakdown:
        return ""
    labels = {
        "department": "销售部" if viewpoint == "产品部视角" else "产品部",
        "region": "区域", "customer": "客户", "product": "产品型号",
    }
    by_dimension: dict[str, list[dict]] = {}
    for row in growth.coverage_breakdown:
        by_dimension.setdefault(row.dimension, []).append({
            "name": row.name,
            "target": row.annual_target_gwh,
            "forecast": row.opportunity_forecast_gwh,
            "gap": row.annual_target_gwh - row.opportunity_forecast_gwh,
            "coverage": pct(row.opportunity_forecast_gwh, row.annual_target_gwh),
        })
    parts = []
    for dimension in ("department", "region", "customer", "product"):
        rows = by_dimension.get(dimension)
        if not rows:
            continue
        top = sorted(rows, key=lambda item: (-item["gap"], item["name"]))[0]
        coverage = f"{top['coverage']:.1f}%" if top["coverage"] is not None else "—"
        parts.append(
            f"{labels[dimension]}中 {top['name']} 覆盖缺口最大，为 {top['gap']:.2f} GWh"
            f"（年度目标 {top['target']:.2f} GWh，本年度总预测 {top['forecast']:.2f} GWh，"
            f"覆盖率 {coverage}）"
        )
    if not parts:
        return ""
    hints = reason_hints(definitions, ["F001", "F005"])
    suffix = f"待核实根因方向：{hints}。" if hints else ""
    return "；".join(parts) + "。" + suffix


def build_growth(
    evidence: ComponentEvidence,
    definitions: WorkbookDefinitions,
    *,
    interpret: Interpreter | None = None,
) -> tuple[list[tuple[str, str, dict, None]], dict]:
    publications: list[tuple[str, str, dict, None]] = []
    result: dict = {}

    market_forecast_analysis = None
    market_shipments_analysis = None
    if evidence.market_forecast:
        market_forecast_analysis = analyze_market_forecast(evidence.market_forecast, definitions)
        publications.append((
            "market-region-growth", "ai-summary-card",
            build_market_forecast(evidence.market_forecast, definitions), None,
        ))
    if evidence.market_shipments:
        market_shipments_analysis = analyze_market_shipments(
            evidence.market_shipments, definitions, evidence.viewpoint,
        )
        publications.append((
            "market-share", "ai-summary-card",
            build_market_share(
                evidence.market_shipments, definitions, evidence.viewpoint,
            ), None,
        ))
    market_level = market_dimension_level(
        definitions, market_forecast_analysis, market_shipments_analysis, evidence.viewpoint,
    )
    market_risk, market_root = _market_facts(market_forecast_analysis, market_shipments_analysis)
    result["market"] = {
        "level": market_level,
        "forecast": market_forecast_analysis,
        "shipments": market_shipments_analysis,
        "risk": market_risk,
        "rootCause": market_root,
    }

    if evidence.growth is None:
        if evidence.market_forecast or evidence.market_shipments:
            result["growth"] = None
        return publications, result

    growth = evidence.growth
    high, middle, low = coverage_boundaries(definitions)
    coverage = pct(growth.forecast_gwh, growth.annual_target_gwh)
    level = grade_coverage(definitions, coverage)
    target_gap = growth.annual_target_gwh - growth.forecast_gwh
    reserve_gap = growth.annual_target_gwh * high / 100 - growth.forecast_gwh
    if coverage is not None:
        fact = (
            f"有效商机预测 **{growth.forecast_gwh:.2f} GWh**，"
            f"覆盖年度出货目标 **{coverage:.1f}%**（储备建议值 {high:.0f}%）。"
        )
    else:
        fact = f"有效商机预测 **{growth.forecast_gwh:.2f} GWh**，年度出货目标为零，覆盖率待评估。"
    selection, options = _selection(growth, definitions, interpret)
    selected = selection.observation_ids

    coverage_root = _coverage_root_cause(growth, definitions, evidence.viewpoint)
    customer_facts = None
    if evidence.customers is not None:
        from .component_customers import growth_customer_facts
        customer_facts = growth_customer_facts(
            evidence.customers, definitions, evidence.viewpoint,
        )
    launch_facts = _launch_facts(growth, definitions)

    dimension_info: dict[str, dict] = {
        "market": {
            "level": market_level,
            "risk": market_risk,
            "rootCause": market_root,
        },
        "customer": {
            "level": customer_facts["level"] if customer_facts else None,
            "risk": customer_facts["risk"] if customer_facts else "暂无对应业务证据。",
            "rootCause": customer_facts["rootCause"] if customer_facts else "",
        },
        "opportunity": {
            "level": level,
            "risk": fact,
            "rootCause": coverage_root,
        },
        "launch": {
            "level": launch_facts["level"],
            "risk": launch_facts["risk"],
            "rootCause": launch_facts["rootCause"],
        },
    }
    # Observations can still raise hypotheses for a dimension without structured
    # root-cause evidence; existing behaviour is preserved for callers that
    # only provide the legacy growth observations.
    items = []
    for dimension, code in GROWTH_DIMENSIONS.items():
        info = dimension_info[dimension]
        ids = [row for row in selected if options[row]["dimension"] == dimension]
        findings = [f"{options[row]['label']} {options[row]['value']} {options[row]['unit']}" for row in ids]
        hypotheses = list(dict.fromkeys(
            options[row]["candidate_causes"][cause] for row in ids for cause in selection.causes.get(row, [])
        ))
        risk_text = info["risk"]
        if dimension == "opportunity" and info["rootCause"]:
            pass
        elif findings and dimension != "opportunity":
            risk_text = "；".join(findings) if risk_text == "暂无对应业务证据。" else risk_text + "；" + "；".join(findings)
        root_cause = info["rootCause"]
        if hypotheses:
            hypothesis_text = "待核查：" + "、".join(hypotheses)
            root_cause = root_cause + hypothesis_text if root_cause else hypothesis_text
        if not root_cause:
            root_cause = "暂无可核验的根因证据。"
        title = definitions.risks.get(code, {}).get("风险名称", DIMENSION_LABELS[dimension])
        item = {
            "id": dimension,
            "title": f"【{title}】",
            "levelLabel": level_label(info["level"]),
            "confidence": "待评估",
            "risk": risk_text,
            "rootCause": root_cause,
        }
        if info["level"] is not None:
            item["level"] = info["level"]
        items.append(item)

    # Overall judgement follows V1.6 row 3: one overall verdict and the single
    # dimension needing intervention most; coverage facts stay traceable.
    known_levels = {
        dimension: info["level"] for dimension, info in dimension_info.items()
        if info["level"] is not None
    }
    overall_level = max(known_levels.values()) if known_levels else level
    if known_levels:
        worst_candidates = [dimension for dimension, value in known_levels.items()
                            if value == overall_level]
        worst = worst_candidates[0]
    else:
        worst = "opportunity"
    supplemental = [
        f"{options[row]['label']} {options[row]['value']} {options[row]['unit']}" for row in selected[:6]
    ]
    if coverage is not None:
        content = (
            f"总体判断：**{verdict(overall_level)}**（{level_label(overall_level)}）。"
            + fact
            + f"较年度目标缺口 **{target_gap:.2f} GWh**，距 {high:.0f}% 储备建议线差 "
            + f"**{reserve_gap:.2f} GWh**。最需干预：{DIMENSION_LABELS[worst]}。"
        )
    else:
        content = (
            f"总体判断：**{verdict(overall_level)}**（{level_label(overall_level)}）。"
            + fact + f"最需干预：{DIMENSION_LABELS[worst]}。"
        )
    if supplemental:
        content += "\n\n" + "；".join(supplemental)
    publications.extend([
        ("growth-summary", "ai-summary-card", {"title": "AI 总结", "content": content}, None),
        ("growth-insight", "ai-risk-insight-cards", {"items": items}, None),
    ])
    result["growth"] = {
        "coverage": coverage,
        "level": level,
        "forecast_gwh": growth.forecast_gwh,
        "target_gwh": growth.annual_target_gwh,
        "target_gap": target_gap,
        "reserve_gap": reserve_gap,
        "worst_dimension": worst,
        "overall_level": overall_level,
        "dimensions": dimension_info,
        "customer": customer_facts,
        "launch": launch_facts,
        "selected_observations": [
            f"{options[row]['label']} {options[row]['value']} {options[row]['unit']}" for row in selected
        ],
    }
    return publications, result
