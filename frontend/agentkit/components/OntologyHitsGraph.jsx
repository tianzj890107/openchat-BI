import React, {useEffect, useMemo, useRef, useState} from "react";
import {RotateCcw, X} from "lucide-react";
import {createSigmaOntologyRenderer} from "@boulderaitech/ontology-graph";

import {buildGraph} from "../../src/ontologyGraphModel.js";
import {mergeOntologyHitGraphs, ontologyHitKey, ontologyHitType} from "../../src/ontologyHitsGraphModel.js";
import {ONTOLOGY_TYPES, ontologyTypeKind} from "../../src/ontologyTypes.js";
import {fetchSubgraph} from "../api.js";
import {ontologyHitBatches, subgraphRequest} from "../results.js";
import OntologyGraph from "./OntologyGraph.jsx";

const filterLabels = new Map(ONTOLOGY_TYPES.map(([, kind, , , , label]) => [kind, label]));
const previousFilters = [
  ["term", "术语"], ["business_object", "业务对象"], ["logical_entity", "逻辑实体"], ["attribute", "属性"],
  ["relation", "关系"], ["metric", "指标"], ["activity", "活动"], ["rule", "规则"], ["dimension", "维度"],
  ["process", "流程"], ["meta_relation", "元模型关系"], ["table_node", "表节点"], ["column", "列"],
];
const baseFilters = new Map(previousFilters);
for (const [kind, label] of filterLabels) {
  if (!baseFilters.has(kind)) baseFilters.set(kind, label);
}
for (const [kind, label] of [["Risk", "风险"], ["Issue", "问题"], ["Goal", "目标"]]) {
  filterLabels.set(kind.toLowerCase(), label);
}

const inferenceLabels = {path: "间接路径", neighborhood: "平台邻域", cohit: "同次检索命中"};

export default function OntologyHitsGraph({hits, turns, sessionId, onClose}) {
  const canvas = useRef(null);
  const closeButton = useRef(null);
  const renderer = useRef(null);
  const contexts = useRef(new Map());
  const [filters, setFilters] = useState({});
  const [fetchState, setFetchState] = useState({loading: true, incomplete: false});
  const [renderFailed, setRenderFailed] = useState(false);
  const [anchor, setAnchor] = useState(null);
  // A stream can change the conversation without changing its set of hits.
  const hitSignature = JSON.stringify(hits.map(({code, kind, name, display, repositoryId, source}) => ({
    code, kind, name, display, source, repository_id: repositoryId,
  })));
  const entities = useMemo(() => JSON.parse(hitSignature), [hitSignature]);

  useEffect(() => {
    const trigger = document.activeElement;
    return () => trigger?.focus?.({preventScroll: true});
  }, []);

  useEffect(() => {
    if (!anchor) closeButton.current?.focus();
  }, [anchor]);

  useEffect(() => {
    const controller = new AbortController();
    const {signal} = controller;
    const pending = entities.filter((entity) => !contexts.current.has(ontologyHitKey(entity)));
    setFetchState({loading: pending.length > 0, incomplete: false});
    let failed = false;
    async function loadContext() {
      while (pending.length && !signal.aborted) {
        const entity = pending.shift();
        const request = subgraphRequest(entity, sessionId);
        if (!request) {
          failed = true;
          continue;
        }
        try {
          const data = await fetchSubgraph(request, signal);
          if (signal.aborted) return;
          if ((data.source && data.source !== entity.source) ||
              (data.repository_id != null && String(data.repository_id) !== entity.repository_id)) {
            failed = true;
            continue;
          }
          contexts.current.set(ontologyHitKey(entity), data);
        } catch {
          if (!signal.aborted) failed = true;
        }
      }
    }
    Promise.all(Array.from({length: Math.min(4, pending.length)}, loadContext)).then(() => {
      if (signal.aborted) return;
      const partial = entities.some((entity) => {
        const context = contexts.current.get(ontologyHitKey(entity));
        return context?.truncated || context?.relation_error || context?.relations_available === false;
      });
      setFetchState({loading: false, incomplete: failed || partial});
    });
    return () => controller.abort();
  }, [entities, sessionId]);

  const batchSignature = JSON.stringify(ontologyHitBatches(turns));
  const graph = useMemo(() => mergeOntologyHitGraphs(entities, contexts.current, filters, {
    infer: true, batches: JSON.parse(batchSignature),
  }), [entities, fetchState, filters, batchSignature]);
  const filterOptions = new Map(baseFilters);
  for (const entity of entities) {
    const kind = ontologyTypeKind(ontologyHitType(entity));
    if (!filterOptions.has(kind)) filterOptions.set(kind, filterLabels.get(String(kind).toLowerCase()) || String(kind));
  }

  useEffect(() => {
    const surface = canvas.current;
    if (anchor || !surface || !graph.nodes.length) return undefined;
    let current;
    try {
      current = createSigmaOntologyRenderer(surface, buildGraph(graph));
      renderer.current = current;
      current.instance.on("clickNode", ({node}) => {
        const hit = graph.nodes.find((entry) => entry.id === node)?.hit;
        if (hit) setAnchor(hit);
      });
      setRenderFailed(false);
    } catch {
      setRenderFailed(true);
      surface.replaceChildren();
    }
    return () => {
      current?.kill();
      renderer.current = null;
    };
  }, [anchor, graph]);

  function handleKeyDown(event) {
    if (event.key === "Escape") onClose();
    if (event.key !== "Tab") return;
    const buttons = [...event.currentTarget.querySelectorAll("button:not([disabled]), summary")];
    const first = buttons[0];
    const last = buttons.at(-1);
    if (document.activeElement === (event.shiftKey ? first : last)) {
      event.preventDefault();
      (event.shiftKey ? last : first).focus();
    }
  }

  if (anchor) {
    return <OntologyGraph hit={anchor} sessionId={sessionId} onBack={() => setAnchor(null)} onClose={onClose} />;
  }

  const inferred = graph.links.filter((edge) => edge.inference);
  const cohitCount = inferred.filter((edge) => edge.inference === "cohit").length;
  const directCount = graph.links.length - inferred.length;
  const inferredCount = inferred.length - cohitCount;
  return (
    <div className="ak-graph" role="dialog" aria-modal="true" aria-label="命中本体" onKeyDown={handleKeyDown}
      onClick={(event) => { if (event.target === event.currentTarget) onClose(); }}>
      <div className="ak-graph-panel ak-hit-graph-panel">
        <header className="ak-graph-head">
          <div>
            <h3 className="ak-graph-title">命中本体</h3>
            <p className="ak-graph-sub">
              当前会话命中 {entities.length} 个本体 · 当前显示 {graph.nodes.length} 个节点、{graph.links.length} 条关系
            </p>
          </div>
          <div className="ak-graph-actions">
            <button type="button" className="ak-ghost ak-graph-icon" title="重置视图" aria-label="重置视图"
              disabled={!graph.nodes.length || renderFailed}
              onClick={() => renderer.current?.instance.getCamera().animatedReset({duration: 250})}>
              <RotateCcw size={16} aria-hidden="true" />
            </button>
            <button type="button" className="ak-ghost ak-graph-icon" title="关闭" aria-label="关闭"
              ref={closeButton} onClick={onClose}>
              <X size={16} aria-hidden="true" />
            </button>
          </div>
        </header>
        <div className="ak-hit-filters" role="toolbar" aria-label="本体类型筛选">
          <span className="ak-hit-filter-label" aria-hidden="true">筛选</span>
          {[...filterOptions].map(([kind, label]) => (
            <button type="button" key={kind} className="ak-ghost" aria-pressed={filters[kind] !== false}
              onClick={() => setFilters((previous) => ({...previous, [kind]: previous[kind] === false}))}>{label}</button>
          ))}
        </div>
        {fetchState.loading && entities.length > 0 ? <p className="ak-hit-graph-notice" role="status">正在加载关联关系…</p> : null}
        {fetchState.incomplete ? <p className="ak-hit-graph-notice" role="status">部分建模关系暂不可用。</p> : null}
        <div className="ak-graph-body">
          <div className="ak-graph-canvas" ref={canvas} role="img" aria-label="命中本体关系图，可拖动缩放，点击节点查看子图" />
          {!graph.nodes.length ? <p className="ak-graph-status" role="status">
            {entities.length ? "当前筛选下没有命中本体。" : "当前会话还没有命中本体。"}
          </p> : null}
          {renderFailed && graph.nodes.length ? (
            <div className="ak-hit-graph-fallback" role="status">
              <p>当前浏览器无法显示关系图。点选命中本体可打开子图。</p>
              {graph.nodes.map((node) => <button key={node.id} type="button" className="ak-ghost"
                onClick={() => setAnchor(node.hit)}>{node.name} · {node.code}</button>)}
            </div>
          ) : null}
        </div>
        {graph.links.length ? (
          <footer className="ak-hit-graph-legend" aria-label="关系图图例">
            {directCount ? <span data-edge="direct">直接关系 {directCount}</span> : null}
            {inferredCount ? <span data-edge="inferred">推导关联 {inferredCount}</span> : null}
            {cohitCount ? <span data-edge="cohit">同次检索 {cohitCount}</span> : null}
            {inferred.length ? (
              <details className="ak-hit-graph-evidence">
                <summary>关联依据</summary>
                <ul>{inferred.map((edge) => (
                  <li key={edge.id}><strong>{inferenceLabels[edge.inference]}</strong> · {edge.evidence.join(" — ")}</li>
                ))}</ul>
              </details>
            ) : null}
          </footer>
        ) : null}
      </div>
    </div>
  );
}
