// 工具调用标题行的一行简介：只展示人可读的查询/对象/目的，不把 SQL 放到首行。
import {factQueryPreview} from "../src/factQueryPreview.js";

function shorten(value, max) {
  const text = String(value || "").replace(/\s+/g, " ").trim();
  return text.length > max ? `${text.slice(0, max - 1)}…` : text;
}

const CODE_RE = /^(?:[A-Z]{1,4}\d{2,}(?:_[A-Z0-9]+)*|(?:BO|LE|AT|M|MET)_[A-Z0-9]+(?:_[A-Z0-9]+)*)$/i;

function readableName(value) {
  const text = typeof value === "string" ? value.trim() : "";
  return text && !CODE_RE.test(text) ? text : "";
}

export function indexOntologyNames(tools) {
  const names = new Map();
  for (const tool of tools) {
    for (const entity of tool.entities || []) {
      const code = String(entity?.code || "").trim().toUpperCase();
      const name = readableName(entity?.name || entity?.label);
      if (!code || !name) continue;
      if (!names.has(code)) names.set(code, name);
      else if (names.get(code) !== name) names.set(code, "");
    }
  }
  return names;
}

function entityPreview(data, output, {entities, ontologyNames}) {
  const target = String(data.entity || "").trim();
  const code = target.toUpperCase();
  const resultName = (entities || []).find((item) =>
    String(item?.code || "").trim().toUpperCase() === code && readableName(item?.name || item?.label));
  if (resultName) return shorten(resultName.name || resultName.label, 80);
  if (code && typeof output === "string") {
    const headings = /^(?:#{1,4}[ \t]+)?(?:业务对象[ \t]+|逻辑实体[ \t]+)?\[([^\]\n]+)\][ \t]+([^\n]+)/gm;
    for (const [, resultCode, heading] of output.matchAll(headings)) {
      if (resultCode.trim().toUpperCase() !== code) continue;
      const name = readableName(heading.replace(/[ \t]+\([^()]*\)[ \t]*$/, ""));
      if (name) return shorten(name, 80);
    }
  }
  return shorten(ontologyNames?.get(code) || readableName(data.entity), 80) || "查看本体定义";
}

const chartTypes = {
  bar: "柱状图", horizontal_bar: "条形图", line: "折线图", area: "面积图", pie: "饼图", scatter: "散点图",
};

function renderPreview(name, data, {table, chart, multiChart}) {
  if (name === "TableGenerate") {
    const title = shorten(readableName(table?.title) || readableName(data.title), 80) || "生成结果表格";
    const rows = table?.rows ?? data.rows;
    return Array.isArray(rows) ? `${title} · ${rows.length} 行` : title;
  }
  if (name === "ChartGenerateMultiDim") {
    return shorten(readableName(multiChart?.title) || readableName(data.title), 80) || "生成多维图表";
  }
  const title = shorten(readableName(chart?.title) || readableName(data.title), 80);
  const type = chart?.chart_type || data.chart_type;
  const kind = Object.hasOwn(chartTypes, type) ? chartTypes[type] : "";
  return [title, kind].filter(Boolean).join(" · ") || "生成结果图表";
}

function metricNamesFromOutput(output) {
  if (typeof output !== "string") return [];
  const start = output.indexOf("{");
  if (start < 0) return [];
  try {
    const data = JSON.parse(output.slice(start));
    const metrics = data?.scope?.metrics;
    if (Array.isArray(metrics)) {
      const names = metrics.map((item) => item?.display_name).filter(Boolean);
      if (names.length) return names;
    }
    const map = data?.semantic?.metric_names;
    return map && typeof map === "object" ? Object.values(map).filter(Boolean) : [];
  } catch {
    return [];
  }
}

function metricPreview(input, output) {
  const names = metricNamesFromOutput(output);
  if (names.length) return shorten(names.join("、"), 80);
  // 没有显示名时不要退化成 B01/B02 这类编码。
  const explicit = input?.metric_names || input?.metrics;
  if (Array.isArray(explicit)) {
    const labels = explicit.map((item) => (typeof item === "string" ? readableName(item) : readableName(item?.display_name || item?.label))).filter(Boolean);
    if (labels.length) return shorten(labels.join("、"), 80);
  }
  return "";
}

export function toolPreview(name, input, output = "", context = {}) {
  let data = input;
  if (typeof data === "string") {
    try {
      data = JSON.parse(data);
    } catch {
      data = null;
    }
  }
  if (name === "Ontology-EntityDescribe") return entityPreview(data || {}, output, context);
  if (name === "DescribeTable") {
    const title = shorten(readableName(data?.table_label || data?.display_name), 80) || "查看数据表结构";
    const columns = typeof output === "string" ? output.match(/^#[^\n]*[—–][ \t]*(\d+)[ \t]+columns?\b/m)?.[1] : undefined;
    return columns ? `${title} · ${columns} 个字段` : title;
  }
  if (["TableGenerate", "ChartGenerate", "ChartGenerateMultiDim"].includes(name)) return renderPreview(name, data || {}, context);
  if (!data || typeof data !== "object") return "";
  if (name === "Ontology-FactQuery") return factQueryPreview(data);
  if (name === "MetricCalculation") {
    const labelled = String(output || "").match(/^\[[^\]]+\]\s*([^\n(]+)/m);
    return labelled ? shorten(labelled[1], 80) : (readableName(data.metric) || "");
  }
  if (name === "Ontology-MetricQuery") return metricPreview(data, output);
  for (const key of ["query", "term", "metric", "entity", "table"]) {
    const value = data[key];
    if (typeof value === "string" && readableName(value)) return shorten(readableName(value), 80);
  }
  if (name === "Ontology-RelationQuery" && data.entity) return "关系查询";
  for (const key of ["metric_codes", "dimensions"]) {
    const value = data[key];
    if (Array.isArray(value) && value.length) {
      const names = value.map(readableName).filter(Boolean);
      return names.length ? shorten(names.join("、"), 80) : "";
    }
  }
  return Object.keys(data).length ? "" : "(无参数)";
}
