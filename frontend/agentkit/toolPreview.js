// 工具调用标题行的一行简介：只展示人可读的查询/对象/目的，不把 SQL 放到首行。
import {factQueryPreview} from "../src/factQueryPreview.js";

function shorten(value, max) {
  const text = String(value || "").replace(/\s+/g, " ").trim();
  return text.length > max ? `${text.slice(0, max - 1)}…` : text;
}

export function toolPreview(name, input) {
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
  for (const key of ["query", "term", "metric", "entity", "table", "metric_codes", "dimensions"]) {
    const value = data[key];
    if (Array.isArray(value) && value.length) return shorten(value.join("、"), 80);
    if (typeof value === "string" && value.trim()) return shorten(value, 80);
  }
  if (typeof data.sql === "string" && data.sql.trim()) return shorten(data.sql, 100);
  const keys = Object.keys(data);
  if (!keys.length) return "(无参数)";
  return shorten(JSON.stringify(data), 100);
}
