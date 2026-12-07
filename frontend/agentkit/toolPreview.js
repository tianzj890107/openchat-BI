// 工具调用标题行的一行简介：只展示人可读的查询/对象/目的，不把 SQL 放到首行。
import {factQueryPreview} from "../src/factQueryPreview.js";

function shorten(value, max) {
  const text = String(value || "").replace(/\s+/g, " ").trim();
  return text.length > max ? `${text.slice(0, max - 1)}…` : text;
}

const CODE_RE = /^[A-Z]{1,4}\d{2,}(?:_[A-Z0-9]+)?$/;

function readableName(value) {
  const text = String(value || "").trim();
  return text && !CODE_RE.test(text) ? text : "";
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

export function toolPreview(name, input, output = "") {
  if (!input) return "";
  let data = input;
  if (typeof data === "string") {
    try {
      data = JSON.parse(data);
    } catch {
      return shorten(data, 100);
    }
  }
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
  if (typeof data.sql === "string" && data.sql.trim()) return shorten(data.sql, 100);
  const keys = Object.keys(data);
  if (!keys.length) return "(无参数)";
  return shorten(JSON.stringify(data), 100);
}
