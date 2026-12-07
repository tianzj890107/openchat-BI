import React from "react";
import {Collapsible, CollapsibleContent} from "@radix-ui/react-collapsible";
import {ChevronDownIcon, LoaderIcon} from "lucide-react";
import {toolOntologyHits} from "../results.js";
import {toolPreview} from "../toolPreview.js";

// Adapted from AgentKit `tool-group.aui.tsx`
// (agentkit-ui/src/components/assistant-ui/elements/tool-group.aui.tsx at the
// pinned upstream commit).  The upstream structure is kept — Root / Trigger /
// Content, data-slot markers, count label from the upstream util — while the
// Tailwind classes are replaced by the workbench's own `ak-tools` styles so the
// page renders without a Tailwind pipeline.
import {toolGroupCountLabel} from "../upstream/agentkit-ui/src/components/assistant-ui/utils/tool-display-label";

const ANIMATION_DURATION = 200;

export function ToolGroupRoot({open, children, ...props}) {
  return (
    <Collapsible
      data-slot="tool-group-root"
      open={open}
      {...props}
    >
      {children}
    </Collapsible>
  );
}

export function ActivityLabel({children, active = false}) {
  return (
    <>
      {active ? <LoaderIcon data-slot="tool-group-trigger-loader" className="ak-tools-spinner" /> : null}
      <span data-slot="tool-group-trigger-label" className="ak-tools-label">
        {children}
      </span>
      <ChevronDownIcon data-slot="tool-group-trigger-chevron" className="ak-tools-chevron" />
    </>
  );
}

export function ToolGroupTrigger({count, active = false, children, slot = "tool-group-trigger", open, controls, onClick}) {
  return (
    <button type="button" data-slot={slot} className="ak-tools ak-tools-trigger" aria-expanded={open}
      aria-controls={controls} onClick={onClick} style={{"--animation-duration": `${ANIMATION_DURATION}ms`}}>
      <ActivityLabel active={active}>{children ?? toolGroupCountLabel(count)}</ActivityLabel>
    </button>
  );
}

export function ToolGroupContent({children, id}) {
  return (
    <CollapsibleContent id={id} data-slot="tool-group-content" className="ak-tools-content">
      {children}
    </CollapsibleContent>
  );
}

function ToolValue({label, value}) {
  if (value == null || value === "") return null;
  const text = typeof value === "string" ? value : JSON.stringify(value, null, 2);
  return (
    <div className="ak-tool-value">
      <strong>{label}</strong>
      <pre>{text}</pre>
    </div>
  );
}

const toolActivities = {
  "Ontology-SemanticQuery": "我先查找与问题相关的本体和业务口径。",
  "Ontology-TermDisambiguate": "我先确认问题里的业务术语指什么。",
  "Ontology-EntityDescribe": "我查看这个本体的定义和属性。",
  "Ontology-RelationQuery": "我查询这些本体之间的关系。",
  "Ontology-GraphContext": "我查看这个本体的关联上下文。",
  "Ontology-GraphExpand": "我沿着本体的上下游关系继续查找。",
  "Ontology-FactQuery": "我按已确认的口径查询业务明细。",
  "Ontology-MetricQuery": "我按已确认的口径查询指标数据。",
  MetricCalculation: "我确认指标的计算口径并查询结果。",
  ListBusinessObjects: "我查看这个分析范围内有哪些业务对象。",
  ListTables: "我查看哪些数据可用于这次分析。",
  DescribeTable: "我核对取数所需的字段和口径。",
  TableGenerate: "我把查询结果整理成表格，方便核对。",
  ChartGenerate: "我用图表展示数据的变化或差异。",
  ChartGenerateMultiDim: "我把结果整理成可按多个维度查看的图表。",
  AskUser: "我先请你确认会影响结果的条件。",
  G360ResolveScope: "我先确认这次分析的业务范围。",
  G360GetSubgraph: "我查找分析范围内的相关本体。",
  G360ExecuteQuery: "我按已登记的口径查询业务数据。",
  G360DrillRelation: "我沿着关联对象查看明细。",
  G360EvaluateAndRecord: "我核对查到的数据能支持哪些结论。",
  G360DraftAndRecheck: "我用核实过的证据整理建议和复检计划。",
};

function ToolItem({tool, onOpenOntology}) {
  const hits = toolOntologyHits(tool);
  const preview = toolPreview(tool.name, tool.input, tool.output);
  const failed = Boolean(tool.errorCode || /FAIL|ERROR/i.test(tool.executionStatus || ""));
  const narration = typeof tool.progress === "string" ? tool.progress.trim() : "";
  const progress = narration.match(/^[^\n。！？]+[。！？]?/)?.[0] || toolActivities[tool.name] || "我继续处理这一步分析。";
  return (
    <li data-status={failed ? "error" : tool.status} data-slot="tool-group-item">
      <p className="ak-tool-progress">{progress}</p>
      <details className="ak-tool">
        <summary className="ak-tool-summary">
          <strong className="ak-tool-name">{tool.name}</strong>
          {preview ? <span className="ak-tool-preview" title={preview}>{preview}</span> : null}
        </summary>
        <div className="ak-tool-detail">
          {tool.errorCode ? <p className="ak-tool-error">错误代码 {tool.errorCode}</p> : null}
          <ToolValue label="调用入参" value={tool.input} />
          <ToolValue label="返回内容" value={tool.output} />
          {hits.length ? (
            <section aria-label="本体命中">
              <h4 className="ak-section-title">本体命中</h4>
              <ul className="ak-hits">
                {hits.map((hit) => (
                  <li key={`${hit.repositoryId}:${hit.code}`}>
                    <button type="button" className="ak-hit" data-ontology-code={hit.code} onClick={() => onOpenOntology(hit)}>
                      <span className="ak-hit-name">{hit.name}</span>
                      <span className="ak-hit-code">{hit.code}</span>
                    </button>
                  </li>
                ))}
              </ul>
            </section>
          ) : null}
        </div>
      </details>
    </li>
  );
}

export default function ToolGroup({tools, open, id, onOpenOntology}) {
  return (
    <ToolGroupRoot open={open}>
      <ToolGroupContent id={id}>
        {tools.length ? (
          <ol className="ak-tool-list">
            {tools.map((tool) => (
              <ToolItem key={tool.id} tool={tool} onOpenOntology={onOpenOntology} />
            ))}
          </ol>
        ) : <p className="ak-tools-empty">本轮暂无工具调用。</p>}
      </ToolGroupContent>
    </ToolGroupRoot>
  );
}
