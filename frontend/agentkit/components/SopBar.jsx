import React from "react";
import {presentSop} from "../../src/sopPresentation.js";
import {ToolGroupContent, ToolGroupRoot, ToolGroupTrigger} from "../adapters/ToolGroup.jsx";

const statusLabels = {
  completed: "已完成", in_progress: "执行中", pending: "待执行", failed: "失败", cancelled: "已停止",
};

export function buildSopView(sop, status) {
  const steps = (sop?.todos || []).map((step) => ({...step, text: step.content || step.text}));
  const view = presentSop(steps);
  const current = view.active.find((item) => ["in_progress", "cancelled", "failed"].includes(item.status));
  const label = status === "paused" ? "等待补充条件"
    : status === "interrupted" ? "已停止"
    : status === "error" ? "分析失败"
    : status === "streaming" ? (current ? current.detail : "准备中")
    : steps.length ? "已完成" : "无流程记录";
  return {...view, summary: [...new Set([current?.text, label].filter(Boolean))].join(" · ")};
}

export function SopBarTrigger({view, status, open, id, onClick}) {
  return (
    <div data-agentkit-sop>
      <ToolGroupTrigger slot="sop-trigger" active={status === "streaming"} open={open} controls={id} onClick={onClick}>
        <strong>分析 SOP</strong>
        {view.total ? <span className="ak-activity-count">{view.done}/{view.total}</span> : null}
        {view.summary ? <span className="ak-sop-summary" role="status">{view.summary}</span> : null}
      </ToolGroupTrigger>
    </div>
  );
}

export default function SopBar({view, open, id}) {
  const {active, skipped} = view;
  return (
    <ToolGroupRoot open={open}>
      <ToolGroupContent id={id}>
        <div className="ak-sop">
          {active.length ? (
            <ol className="ak-sop-steps">
              {active.map((step) => (
                <li key={step.text} data-status={step.status}>
                  <span>{step.text}</span><small>{statusLabels[step.status] || statusLabels.pending}</small>
                  {step.detail && step.detail !== step.text ? <span className="ak-sop-detail">{step.detail}</span> : null}
                </li>
              ))}
            </ol>
          ) : null}
          {skipped.length ? <p>本轮无需执行：{skipped.join("、")}</p> : null}
          {!active.length && !skipped.length ? <p>本轮尚无流程记录。</p> : null}
        </div>
      </ToolGroupContent>
    </ToolGroupRoot>
  );
}
