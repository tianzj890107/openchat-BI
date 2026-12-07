import React from "react";
import {Collapsible, CollapsibleContent} from "@radix-ui/react-collapsible";
import {ChevronDownIcon, LoaderIcon} from "lucide-react";
import {toolOntologyHits} from "../results.js";
import {indexOntologyNames, toolPreview} from "../toolPreview.js";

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

const analysisPhases = [
  {tools: ["AskUser", "G360ResolveScope"], description: "我先确认分析范围，明确哪些条件会影响结果。"},
  {tools: ["Ontology-SemanticQuery", "Ontology-TermDisambiguate", "Ontology-EntityDescribe", "Ontology-RelationQuery",
    "Ontology-GraphContext", "Ontology-GraphExpand", "ListBusinessObjects", "G360GetSubgraph"],
    description: "我先确认涉及哪些业务对象和指标口径，再核对它们之间的关系，为后面的查询确定范围。"},
  {tools: ["ListTables", "DescribeTable", "Ontology-FactQuery", "Ontology-MetricQuery", "MetricCalculation",
    "G360ExecuteQuery", "G360DrillRelation"],
    description: "接下来我会核对取数所需的字段，并按确认的口径查询数据。需要拆看的部分会继续查到明细。"},
  {tools: ["G360EvaluateAndRecord", "G360DraftAndRecheck"],
    description: "我会核对现有证据能支持哪些结论，再整理建议和需要复检的问题。"},
  {tools: ["TableGenerate", "ChartGenerate", "ChartGenerateMultiDim", "CockpitDeliverCards"],
    description: "我会把已查询的结果整理成便于核对的表格或图表，突出与问题相关的比较。"},
];
const phaseByTool = new Map(analysisPhases.flatMap((phase) => phase.tools.map((name) => [name, phase])));
const otherPhase = {description: "我会继续处理当前问题，汇总这一步得到的信息。"};

function groupToolPhases(tools) {
  const groups = [];
  for (const tool of tools) {
    let group = groups.at(-1);
    const phase = phaseByTool.get(tool.name) || group?.phase || otherPhase;
    if (group?.phase !== phase) {
      group = {phase, tools: [], narration: ""};
      groups.push(group);
    }
    group.tools.push(tool);
    if (!group.narration && typeof tool.progress === "string") {
      group.narration = tool.progress.trim().split(/\r?\n\s*\r?\n/, 1)[0];
    }
  }
  return groups;
}

function ToolItem({tool, ontologyNames, onOpenOntology}) {
  const hits = toolOntologyHits(tool);
  const preview = toolPreview(tool.name, tool.input, tool.output, {...tool, ontologyNames});
  const failed = Boolean(tool.errorCode || /FAIL|ERROR/i.test(tool.executionStatus || ""));
  return (
    <li data-status={failed ? "error" : tool.status} data-slot="tool-group-item">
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

function ToolPhaseList({tools, onOpenOntology}) {
  const ontologyNames = indexOntologyNames(tools);
  const groups = groupToolPhases(tools);
  return (
    <ol className="ak-tool-list ak-tool-phases">
      {groups.map((group) => (
        <li key={group.tools[0].id}>
          <p className="ak-tool-progress">{group.narration || group.phase.description}</p>
          <ol className="ak-tool-list">
            {group.tools.map((tool) => (
              <ToolItem key={tool.id} tool={tool} ontologyNames={ontologyNames} onOpenOntology={onOpenOntology} />
            ))}
          </ol>
        </li>
      ))}
    </ol>
  );
}

export default function ToolGroup({tools, open, id, onOpenOntology}) {
  return (
    <ToolGroupRoot open={open}>
      <ToolGroupContent id={id}>
        {tools.length ? <ToolPhaseList tools={tools} onOpenOntology={onOpenOntology} />
          : <p className="ak-tools-empty">本轮暂无工具调用。</p>}
      </ToolGroupContent>
    </ToolGroupRoot>
  );
}
