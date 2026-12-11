import { canonicalOntologyType as canonicalType, ontologyTypeKind } from "./ontologyTypes.js";
export const ontologyHitType = (entity) => canonicalType(entity.type || entity.kind);
export const ontologyHitKey = (entity) => JSON.stringify([entity.source || "", entity.repository_id || "", ontologyHitType(entity), entity.code]);

const scopeOf = (entity) => JSON.stringify([entity.source || "", entity.repository_id || ""]);
const nodeKey = (scope, node) => JSON.stringify([scope, canonicalType(node.type), node.code || node.id]);
const sharedAnchorTypes = new Set(["BusinessObject", "LogicalEntity", "Indicator"]);

function inferHitLinks(nodes, links, neighborhoods, batches) {
  const hits = new Map([...nodes].filter(([, node]) => node.hit));
  const idsByHit = new Map([...hits].map(([id, node]) => [ontologyHitKey(node.hit), id]));
  const parents = new Map();
  const adjacency = new Map();
  const inferred = [];
  const root = (id) => {
    while (parents.has(id)) id = parents.get(id);
    return id;
  };
  const connect = (source, target) => {
    const left = root(source);
    const right = root(target);
    if (left === right) return false;
    parents.set(right, left);
    return true;
  };
  const add = (source, target, inference, path) => {
    if (!connect(source, target)) return;
    inferred.push({
      id: JSON.stringify([source, target, inference]), source, target, directed: false, inference,
      evidence: path.map((id) => nodes.get(id)?.name || nodes.get(id)?.code || id),
    });
  };
  for (const {source, target} of links) {
    if (hits.has(source) && hits.has(target)) connect(source, target);
    if (!adjacency.has(source)) adjacency.set(source, new Set());
    if (!adjacency.has(target)) adjacency.set(target, new Set());
    adjacency.get(source).add(target);
    adjacency.get(target).add(source);
  }

  // Project short modeled paths through unhit nodes onto the session hits.
  // Try two hops first, then three, so a longer route cannot shadow a shorter one.
  for (const length of [2, 3]) {
    for (const id of hits.keys()) {
      const paths = [[id]];
      const seen = new Set([id]);
      for (const path of paths) {
        for (const next of adjacency.get(path.at(-1)) || []) {
          if (seen.has(next)) continue;
          seen.add(next);
          if (hits.has(next)) {
            if (path.length === length) add(id, next, "path", [...path, next]);
          } else if (path.length < length) {
            paths.push([...path, next]);
          }
        }
      }
    }
  }

  for (const [id, neighbors] of neighborhoods) {
    for (const neighbor of neighbors) {
      if (hits.has(neighbor)) add(id, neighbor, "neighborhood", [id, neighbor]);
    }
  }
  const hitsByNeighbor = new Map();
  for (const [id, neighbors] of neighborhoods) {
    for (const neighbor of neighbors) {
      if (hits.has(neighbor) || !sharedAnchorTypes.has(nodes.get(neighbor)?.type)) continue;
      const previous = hitsByNeighbor.get(neighbor);
      if (previous) add(previous, id, "neighborhood", [previous, neighbor, id]);
      else hitsByNeighbor.set(neighbor, id);
    }
  }
  for (const batch of batches) {
    const firstByScope = new Map();
    for (const key of batch) {
      const id = idsByHit.get(key);
      if (!id) continue;
      const scope = scopeOf(hits.get(id));
      const first = firstByScope.get(scope);
      if (first) add(first, id, "cohit", [first, id]);
      else firstByScope.set(scope, id);
    }
  }
  return inferred;
}

// Context supplies evidence for edges, never additional overview nodes.
export function mergeOntologyHitGraphs(entities, contexts, filters = {}, { infer = false, batches = [] } = {}) {
  const nodes = new Map();
  const links = new Map();
  const neighborhoods = new Map();
  for (const entity of entities) {
    const context = contexts.get(ontologyHitKey(entity));
    const scope = scopeOf(entity);
    const focus = nodeKey(scope, { type: ontologyHitType(entity), code: entity.code });
    const localIds = new Map();
    for (const node of context?.nodes || []) {
      const id = nodeKey(scope, node);
      localIds.set(node.id || node.code, id);
      nodes.set(id, { ...node, id, type: canonicalType(node.type), focus: false, anchor: false, source: entity.source, repository_id: entity.repository_id });
    }
    for (const edge of context?.links || []) {
      const source = localIds.get(edge.source);
      const target = localIds.get(edge.target);
      if (!source || !target || source === target) continue;
      if (edge.synthetic) {
        if (infer && edge.relationType === "RELATED_NEIGHBOR" && (source === focus || target === focus)) {
          if (!neighborhoods.has(focus)) neighborhoods.set(focus, new Set());
          neighborhoods.get(focus).add(source === focus ? target : source);
        }
        continue;
      }
      const key = JSON.stringify([source, target, edge.relationType || edge.type || edge.label || ""]);
      links.set(key, { ...edge, id: key, source, target });
    }
  }
  for (const entity of entities) {
    const node = { type: ontologyHitType(entity), code: entity.code };
    const id = nodeKey(scopeOf(entity), node);
    nodes.set(id, { ...nodes.get(id), ...node, id, name: entity.name || nodes.get(id)?.name || entity.code,
      source: entity.source, repository_id: entity.repository_id, focus: true, hit: entity });
  }
  const allLinks = [...links.values()];
  if (infer) allLinks.push(...inferHitLinks(nodes, allLinks, neighborhoods, batches));
  const visible = [...nodes.values()].filter((node) => node.hit && filters[ontologyTypeKind(node.type)] !== false);
  const visibleIds = new Set(visible.map((node) => node.id));
  return { nodes: visible, links: allLinks.filter((edge) => visibleIds.has(edge.source) && visibleIds.has(edge.target)) };
}
