// Result adapters for the AgentKit workbench right pane.
//
// The analysis backend attaches results to the `tool_result` event itself:
//   table         {title, columns:[{key,label}], rows:[[...]], summary, ...}
//   chart         {title, chart_type, option:<echarts option>}
//   multi_chart   [chart spec, ...]
//   ontology_entities [{code, kind, name, repository_id, display}]
// These pure functions turn that wire shape into cards, evidence rows and
// subgraph requests so the UI never re-implements extraction (spec §4.2).

import {ontologyHitKey} from "../src/ontologyHitsGraphModel.js";

const ONTOLOGY_CODE_RE = /^[A-Za-z][A-Za-z0-9_]{0,63}$/;
const REGISTERED_ONTOLOGY_CODE_RE = /^[A-Za-z][A-Za-z0-9_-]{0,63}$/;

export function tableModel(spec) {
  if (!spec || !Array.isArray(spec.columns) || !Array.isArray(spec.rows)) return null;
  return {
    id: spec.id || "",
    kind: "table",
    title: spec.title || "明细表",
    columns: spec.columns.map((column) => column?.label ?? column?.key ?? String(column)),
    rows: spec.rows,
    summary: spec.summary || "",
    footnote: spec.footnote || "",
    sourceNote: spec.source_note || "",
  };
}

// Missing values stay missing: rendering them as 0 invents data.
function numericOrNull(value) {
  if (value === null || value === undefined || value === '') return null;
  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed : null;
}

function seriesFromOption(option) {
  return Array.isArray(option?.series) ? option.series : [];
}

function categoriesFromOption(option) {
  const axis = Array.isArray(option?.xAxis) ? option.xAxis[0] : option?.xAxis;
  return Array.isArray(axis?.data) ? axis.data : [];
}

export function chartModel(spec) {
  const option = spec?.option;
  if (!option || typeof option !== "object") return null;
  const chartType = spec.chart_type || option.series?.[0]?.type || "bar";
  const chart = {...spec, chart_type: chartType};
  const series = seriesFromOption(option);
  if (chartType === "pie") {
    const slices = (series[0]?.data || []).filter((point) => point && typeof point === "object");
    return {
      id: spec.id || "",
      kind: "chart",
      chartType,
      title: spec.title || "图表",
      spec: chart,
      slices: slices.map((point) => ({
        name: String(point.name ?? ""),
        value: numericOrNull(point.value),
      })),
    };
  }
  return {
    id: spec.id || "",
    kind: "chart",
    chartType,
    title: spec.title || "图表",
    spec: chart,
    categories: categoriesFromOption(option).map((value) => String(value)),
    series: series.map((entry) => ({
      name: String(entry?.name ?? ""),
      values: (Array.isArray(entry?.data) ? entry.data : []).map((value) => numericOrNull(value)),
    })),
  };
}

/**
 * Multi-dimensional drill-down (ChartGenerateMultiDim): one card keeps every
 * dimension, each with its own ECharts option, plus the default dimension.
 */
export function multiDimModel(spec) {
  if (!spec || !Array.isArray(spec.dimensions)) return null;
  const dimensions = spec.dimensions
    .map((dim) => {
      const chart = chartModel({title: dim.label || dim.key, chart_type: dim.chart_type, option: dim.option,
        source_note: dim.source_note || spec.source_note || spec.metric_code || ""});
      if (!chart) return null;
      return {key: dim.key, label: dim.label || dim.key, summary: dim.summary || "", chart};
    })
    .filter(Boolean);
  if (!dimensions.length) return null;
  const preferred = dimensions.find((dim) => dim.key === spec.default_dim);
  return {
    kind: "chart",
    chartType: "multi",
    title: spec.title || "维度洞察",
    summary: spec.summary || "",
    dimensions,
    defaultKey: (preferred || dimensions[0]).key,
  };
}

function parsedToolOutput(output) {
  if (output && typeof output === "object") return output;
  if (typeof output !== "string") return null;
  const text = output.trim();
  if (!text || !/^[[{]/.test(text)) return null;
  try { return JSON.parse(text); } catch { return null; }
}

// The 360 tools answer with evidence JSON ({columns, rows, evidenceId, ...})
// rather than the workbench's <TABLE_SPEC> block; adapt it into one card.
function tableFrom360Output(tool) {
  const data = parsedToolOutput(tool?.output);
  if (!data || !Array.isArray(data.columns) || !Array.isArray(data.rows) || !data.rows.length) return null;
  // Shared query envelopes use the Workbench's TableGenerate delivery path.
  if (data.provenance && data.data) return null;
  const columns = data.columns
    .map((column) => (column && typeof column === "object"
      ? column.label ?? column.key ?? column.code ?? column.column
      : column))
    .filter((column) => column !== null && column !== undefined && column !== "");
  if (!columns.length) return null;
  const rows = data.rows.map((row) => (Array.isArray(row) ? row : columns.map((column) => row?.[column])));
  const notes = [];
  if (data.rowCount) notes.push(`${data.rowCount} 行`);
  if (data.previewRows && data.rowCount > data.previewRows) notes.push(`预览 ${data.previewRows} 行`);
  if (data.evidenceId) notes.push(`证据 ${data.evidenceId}`);
  return tableModel({
    id: `${tool.id}:360-table`,
    title: tool.name ? `${tool.name} 结果` : "查询结果",
    columns,
    rows,
    summary: notes.join(" · "),
    source_note: data.queryStatus || "",
  });
}

/** One tool call may return a table, a chart, or several charts. */
export function toolBoardItems(tool) {
  const items = [];
  const table = tableModel(tool?.table);
  if (table) items.push({...table, id: `${tool.id}:table`, toolId: tool.id});
  const chart = chartModel(tool?.chart);
  if (chart) items.push({...chart, id: `${tool.id}:chart`, toolId: tool.id});
  const multi = multiDimModel(tool?.multiChart);
  if (multi) items.push({...multi, id: `${tool.id}:multi`, toolId: tool.id});
  // Legacy shape kept for streams that nest results inside `output`.
  const nested = tool?.output || {};
  if (!table && nested.table) {
    const fallback = tableModel(nested.table);
    if (fallback) items.push({...fallback, id: `${tool.id}:output-table`, toolId: tool.id});
  }
  if (!chart && nested.chart && !Array.isArray(tool?.multiChart)) {
    const fallback = chartModel(nested.chart);
    if (fallback) items.push({...fallback, id: `${tool.id}:output-chart`, toolId: tool.id});
  }
  if (!table && !nested.table) {
    const adapted = tableFrom360Output(tool);
    if (adapted) items.push({...adapted, toolId: tool.id});
  }
  return items;
}

/** Flatten one turn's tool calls into board cards (stable ids, no duplicates). */
export function turnsBoardItems(turns) {
  const items = [];
  const seen = new Set();
  for (const turn of turns || []) {
    for (const tool of turn.assistant?.tools || []) {
      for (const item of toolBoardItems(tool)) {
        if (seen.has(item.id)) continue;
        seen.add(item.id);
        items.push(item);
      }
    }
  }
  return items;
}

/** One turn's cards, keeping results attached to the question that produced them. */
export function turnBoardItems(turn) {
  return turnsBoardItems(turn ? [turn] : []);
}

const sectionTypes = [
  {kind: "conclusion", title: "结论", heading: /^(?:📌\s*.*|(?:关键)?结论(?:[（(].*)?)$/},
  {kind: "rootcause", title: "根因分析", heading: /^(?:[🔍🔎].*|根因(?:分析|证据链)?(?:[（(].*)?)$/u},
  {kind: "actions", title: "行动建议", heading: /^(?:💡.*|(?:行动|管理|决策与?|执行|改进|处置)?建议(?:雏形)?|下一步行动|行动方案)$/},
];

export function turnSections(turn) {
  const sections = new Map((turn.sections || []).map((section) => [section.kind, section]));
  const answer = turn.assistant?.text || "";
  let current;
  const extracted = new Map();
  for (const line of answer.split("\n")) {
    const heading = line.match(/^\s*(?:#{1,6}\s+(.+)|\*\*([^*]+)\*\*\s*)$/);
    if (heading) {
      const label = (heading[1] || heading[2]).replace(/[:：*]+\s*$/, "").trim();
      current = sectionTypes.find((type) => type.heading.test(label));
      if (current) extracted.set(current.kind, {kind: current.kind, title: current.title, lines: []});
    } else if (current) {
      extracted.get(current.kind).lines.push(line);
    }
  }
  for (const {kind, title, lines} of extracted.values()) {
    const content = lines.join("\n").trim();
    if (content && !/^(一句话|分层展开|基于证据链|用\s*`?TableGenerate|用\s*`?ChartGenerate)/.test(content) && !sections.has(kind)) {
      sections.set(kind, {kind, title, content});
    }
  }
  if (turn.delivery?.length) {
    const content = turn.delivery.map(({title, content, evidence}) =>
      [`- ${[title, content].filter(Boolean).join("：")}`, evidence && `  依据：${evidence}`].filter(Boolean).join("\n"),
    ).join("\n");
    sections.set("actions", {kind: "actions", title: "行动建议", content});
  }
  return sectionTypes.flatMap(({kind}) => sections.has(kind) ? [sections.get(kind)] : []);
}

export function chartInsightPrompt(chart) {
  const source = chart?.source_note;
  const metric = source?.match(/M\d{3}/)?.[0];
  return metric ? `[深入洞察] 图表标题:"${chart.title || "图表"}";指标:${metric};来源口径:${source}` : "";
}

/** Keep the hits tied to the tool that actually returned them. */
export function toolOntologyHits(tool) {
  return ontologyHits({turns: [{assistant: {tools: [tool]}}]});
}

function ontologyHitIdentity(entity) {
  const repositoryId = String(entity?.repository_id || entity?.repositoryId || "");
  return {
    code: String(entity?.code || "").trim(),
    kind: entity?.kind || entity?.type || "ontology",
    source: entity?.source || (repositoryId ? "remote" : "local"),
    repository_id: repositoryId,
  };
}

/** Deduped ontology hits; the same code in two repositories stays two hits. */
export function ontologyHits(state) {
  const hits = [];
  const seen = new Set();
  function addHit(entity, toolId, turnId) {
    const identity = ontologyHitIdentity(entity);
    const {code, kind, source, repository_id: repositoryId} = identity;
    if (!code) return;
    const key = ontologyHitKey(identity);
    if (seen.has(key)) return;
    seen.add(key);
    hits.push({
      code,
      kind,
      source,
      name: entity.name || entity.display || code,
      display: entity.display || "",
      repositoryId,
      library: repositoryId,
      toolId,
      turnId,
    });
  }
  for (const turn of state?.turns || []) {
    for (const tool of turn.assistant?.tools || []) {
      for (const entity of tool.entities || []) {
        addHit(entity, tool.id, turn.id);
      }
    }
  }
  for (const entity of state?.legacyHits || []) addHit(entity);
  return hits;
}

export function ontologyHitBatches(turns) {
  const batches = [];
  for (const turn of turns) {
    for (const tool of turn.assistant?.tools || []) {
      if (tool.status !== "done" || tool.errorCode || !tool.entities || tool.entities.length < 2) continue;
      const hits = tool.entities.map(ontologyHitIdentity).filter((entity) => entity.code);
      if (hits.length > 1) batches.push(hits.map(ontologyHitKey));
    }
  }
  return batches;
}

/** One evidence row per tool call, so the board can explain where values came from. */
export function evidenceItems(state) {
  const rows = [];
  for (const turn of state?.turns || []) {
    for (const tool of turn.assistant?.tools || []) {
      if (tool.status !== "done" && !tool.errorCode) continue;
      rows.push({
        id: `${turn.id}:${tool.id}`,
        turnId: turn.id,
        toolId: tool.id,
        tool: tool.name,
        durationMs: Number(tool.durationMs) || 0,
        hitCount: (tool.entities || []).length,
        status: tool.errorCode ? "error" : "ok",
        errorCode: tool.errorCode || "",
      });
    }
  }
  return rows;
}

/** Subgraph request for one hit; invalid codes never reach the API. */
export function subgraphRequest(hit, sessionId, strategy = "context") {
  const code = String(hit?.code || "").trim();
  const repositoryId = String(hit?.repositoryId || hit?.repository_id || "");
  const pattern = repositoryId === "cockpit-360" ? REGISTERED_ONTOLOGY_CODE_RE : ONTOLOGY_CODE_RE;
  if (!pattern.test(code)) return null;
  const request = {
    code,
    type: hit.kind || hit.type || "ontology",
    strategy: strategy === "expand" ? "expand" : "context",
    session_id: sessionId || "",
  };
  if (repositoryId) request.repository_id = repositoryId;
  return request;
}
