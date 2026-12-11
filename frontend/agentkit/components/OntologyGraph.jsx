import React, {useEffect, useMemo, useRef, useState} from "react";
import {RotateCcw, X} from "lucide-react";

import {createSigmaOntologyRenderer} from "@boulderaitech/ontology-graph";
import {prepareRadialLayout, radialGraphOption} from "@boulderaitech/ontology-graph/radial";

import {ANCHOR_SUBGRAPH_COLORS, anchorSubgraph, buildGraph, buildRadialGraph} from "../../src/ontologyGraphModel.js";
import {fetchSubgraph} from "../api.js";
import {subgraphRequest} from "../results.js";
import {loadEcharts} from "./ProBiChart.jsx";

function mountRadialSubgraph(surface, data, onNode) {
  const graph = buildRadialGraph(data, ANCHOR_SUBGRAPH_COLORS);
  const chart = window.echarts.init(surface);
  const redraw = () => {
    const prepared = prepareRadialLayout(graph, graph.layerDefinitions.map(({key}) => key), {
      width: surface.clientWidth || 800,
      height: surface.clientHeight || 600,
      layerDefinitions: graph.layerDefinitions,
      centerLayer: graph.centerLayer,
    });
    if (!prepared) throw new Error("语义环形布局不可用");
    chart.resize();
    const option = radialGraphOption(prepared);
    chart.setOption({...option, tooltip: {...option.tooltip, renderMode: "richText"}}, {notMerge: true});
  };
  const observer = new ResizeObserver(redraw);
  try {
    redraw();
    chart.on("click", ({dataType, data: node}) => {
      if (dataType === "node" && !node?.layoutAnchor) onNode(node?.id);
    });
    observer.observe(surface);
  } catch (error) {
    chart.dispose();
    throw error;
  }
  return {
    reset: redraw,
    destroy() { observer.disconnect(); chart.dispose(); },
  };
}

/**
 * Ontology subgraph for one hit.
 *
 * Uses the same shared renderer and graph model as the Pro UI workbench, so a
 * node means the same thing on both pages.  The payload comes from
 * /api/ontology/subgraph and is re-checked against the current session.
 */
export default function OntologyGraph({hit, sessionId, onBack, onClose}) {
  const canvasRef = useRef(null);
  const rendererRef = useRef(null);
  const exitButton = useRef(null);
  const [payload, setPayload] = useState(null);
  const [status, setStatus] = useState("loading");
  const [message, setMessage] = useState("正在加载本体子图…");
  const [selected, setSelected] = useState(null);
  const [query, setQuery] = useState({strategy: "context"});
  const [loadedStrategy, setLoadedStrategy] = useState("");
  const [layout, setLayout] = useState("cluster");
  const [showAttributes, setShowAttributes] = useState(false);
  const [renderReady, setRenderReady] = useState(false);
  const [renderError, setRenderError] = useState("");
  const graph = useMemo(() => payload && anchorSubgraph(payload, showAttributes), [payload, showAttributes]);

  useEffect(() => {
    const trigger = document.activeElement;
    exitButton.current?.focus();
    return () => trigger?.focus?.({preventScroll: true});
  }, []);

  useEffect(() => {
    const request = subgraphRequest(hit, sessionId, query.strategy);
    if (!request) {
      setStatus("error");
      setMessage("该本体编码无法定位子图，请从工具命中中重新选择。");
      return undefined;
    }
    const controller = new AbortController();
    setStatus("loading");
    setMessage("正在加载本体子图…");
    setPayload(null);
    setSelected(null);
    fetchSubgraph(request, controller.signal)
      .then((data) => {
        if (controller.signal.aborted) return;
        setLoadedStrategy(query.strategy);
        const nodes = Array.isArray(data.nodes) ? data.nodes : [];
        if (!nodes.length) {
          setStatus("empty");
          setMessage("当前本体没有可展示的关联节点。");
          return;
        }
        setPayload({...data, nodes, links: Array.isArray(data.links) ? data.links : []});
        setStatus("ready");
        setMessage(data.relation_error || (data.relations_available === false ? "平台暂未返回建模关系" : ""));
      })
      .catch((error) => {
        if (controller.signal.aborted) return;
        setLoadedStrategy("");
        setStatus("error");
        setMessage(`子图加载失败：${error.message}`);
      });
    return () => controller.abort();
  }, [hit, sessionId, query]);

  useEffect(() => {
    const surface = canvasRef.current;
    if (status !== "ready" || !graph || !surface) return undefined;
    let active = true;
    setRenderReady(false);
    setRenderError("");
    setSelected(null);
    const onNode = (id) => setSelected(graph.nodes.find((node) => String(node.id || node.code) === String(id)) || null);
    async function render() {
      if (layout === "radial") {
        await loadEcharts();
        if (!active) return;
        rendererRef.current = mountRadialSubgraph(surface, graph, onNode);
      } else {
        const renderer = createSigmaOntologyRenderer(surface, buildGraph(graph, ANCHOR_SUBGRAPH_COLORS));
        renderer.instance.on("clickNode", ({node}) => onNode(node));
        rendererRef.current = {
          destroy: () => renderer.kill(),
          reset: () => renderer.instance.getCamera().animatedReset({duration: 250}),
        };
      }
      setRenderReady(true);
    }
    void render().catch(() => {
      if (!active) return;
      surface.replaceChildren();
      setRenderError(layout === "radial" ? "语义环形图加载失败，可切换关系聚类。" : "关系聚类图加载失败，可切换语义环形。");
    });
    return () => {
      active = false;
      rendererRef.current?.destroy();
      rendererRef.current = null;
    };
  }, [status, graph, layout]);

  return (
    <div className="ak-graph" role="dialog" aria-modal="true" aria-label="本体子图"
      onKeyDown={(event) => { if (event.key === "Escape") (onBack || onClose)(); }}>
      <div className="ak-graph-panel">
        <header className="ak-graph-head">
          <div>
            <h3 className="ak-graph-title">{hit?.name || hit?.code || "本体子图"}</h3>
            <p className="ak-graph-sub">
              {hit?.code} · {graph ? `显示 ${graph.nodes.length} 个节点、${graph.links.length} 条关系` : message}
              {graph && message ? ` · ${message}` : ""}
            </p>
          </div>
          <div className="ak-graph-actions">
            {onBack ? <button type="button" className="ak-ghost" ref={exitButton} onClick={onBack}>返回命中本体</button> : null}
            <button
              type="button"
              className="ak-ghost"
              disabled={status === "loading" || loadedStrategy === "context"}
              onClick={() => setQuery({strategy: "context"})}
            >
              子图检索
            </button>
            <button
              type="button"
              className="ak-ghost"
              disabled={status === "loading" || loadedStrategy === "expand"}
              onClick={() => setQuery({strategy: "expand"})}
            >
              关系扩散
            </button>
            <select className="ak-graph-layout" aria-label="子图布局" value={layout} onChange={(event) => setLayout(event.target.value)}>
              <option value="cluster">关系聚类</option>
              <option value="radial">语义环形</option>
            </select>
            {graph?.collapsibleCount ? (
              <button type="button" className="ak-ghost" onClick={() => setShowAttributes(!showAttributes)}>
                {showAttributes ? "收起末端属性" : `显示 ${graph.collapsibleCount} 个末端属性`}
              </button>
            ) : null}
            <button
              type="button"
              className="ak-ghost ak-graph-icon"
              title="重置视图"
              aria-label="重置视图"
              onClick={() => rendererRef.current?.reset()}
              disabled={status !== "ready" || !renderReady}
            >
              <RotateCcw size={16} aria-hidden="true" />
            </button>
            <button type="button" className="ak-ghost ak-graph-icon" title="关闭" aria-label="关闭"
              ref={onBack ? undefined : exitButton} onClick={onClose}>
              <X size={16} aria-hidden="true" />
            </button>
          </div>
        </header>
        <div className="ak-graph-body">
          <div className="ak-graph-canvas" ref={canvasRef} role="img" aria-label="本体关系图，可拖动缩放" />
          {status !== "ready" ? (
            <p className="ak-graph-status" role="status">{message}</p>
          ) : null}
          {status === "ready" && !renderReady ? (
            <p className="ak-graph-status" role="status">{renderError || "正在绘制本体子图…"}</p>
          ) : null}
          {selected ? (
            <aside className="ak-graph-detail">
              <strong>{selected.name || selected.code}</strong>
              <dl>
                <dt>编码</dt><dd>{selected.code || selected.id}</dd>
                <dt>类型</dt><dd>{selected.type || "unknown"}</dd>
                {selected.properties?.definition || selected.properties?.description ? (
                  <>
                    <dt>说明</dt><dd>{selected.properties.definition || selected.properties.description}</dd>
                  </>
                ) : null}
              </dl>
            </aside>
          ) : null}
        </div>
      </div>
    </div>
  );
}
