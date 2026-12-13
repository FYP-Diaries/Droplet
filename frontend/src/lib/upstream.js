// Which results a step can use: the outputs of every step that runs before it.
// "Before" means reachable backwards along the wires, so a step on a different
// branch never offers its results.
export function stepsBefore(nodeId, edges) {
  const before = new Set()
  const queue = [nodeId]
  while (queue.length) {
    const current = queue.shift()
    for (const e of edges) {
      if (e.target === current && !before.has(e.source)) {
        before.add(e.source)
        queue.push(e.source)
      }
    }
  }
  return before
}

// [{ nodeId, stepLabel, key, label, type }] for every output of every earlier step,
// in canvas order. The engine fills these in when the run reaches this step.
export function availableResults(nodeId, nodes, edges, definitionFor) {
  const before = stepsBefore(nodeId, edges)
  const results = []
  for (const node of nodes) {
    if (!before.has(node.id)) continue
    const def = definitionFor(node)
    for (const out of def?.outputs ?? []) {
      results.push({ nodeId: node.id, stepLabel: def.label, key: out.key, label: out.label, type: out.type })
    }
  }
  return results
}

// For the backend check: { node_id: [output keys] } of the earlier steps.
export function upstreamForCheck(results) {
  const map = {}
  for (const r of results) (map[r.nodeId] ??= []).push(r.key)
  return map
}