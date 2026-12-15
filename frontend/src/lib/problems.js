// Plain-language help built from the backend's problem list.
//
// Problem shape (shared with Fayzan's form, see plan/demo-eve-15dec.md):
//   { level: "todo" | "error" | "warning", code, message, node_id, field }
//   todo    : not finished yet (not wired in, a required field is empty)
//   error   : a real mistake to fix
//   warning : worth knowing; the workflow can still run
// The backend already writes each message for non-technical users. This file
// picks the ONE next thing to do, so the guide bar can lead with it.

export const isTodo = (p) => p.level === 'todo'
export const isBlocking = (p) => p.level === 'error' || p.level === 'todo'

// Words for the small label in front of a problem.
export const LEVEL_WORDS = { error: 'Fix', todo: 'To do', warning: 'Note' }
export const LEVEL_TONE = { error: 'error', todo: 'warning', warning: 'neutral' }

// The problems for one step.
export const problemsFor = (validation, nodeId) => (validation?.problems ?? []).filter((p) => p.node_id === nodeId)

// "error" if any problem is a Fix, else "todo", else "warning", else null.
export function worstLevel(problems) {
  if (problems.some((p) => p.level === 'error')) return 'error'
  if (problems.some((p) => p.level === 'todo')) return 'todo'
  if (problems.some((p) => p.level === 'warning')) return 'warning'
  return null
}

// Steps left to right, as people read the canvas.
const byPosition = (a, b) => a.position.x - b.position.x || a.position.y - b.position.y

// The step a wire should most likely come from: the nearest step to the left
// that has a free exit, or the trigger.
function likelySource(target, nodes, edges) {
  const left = nodes.filter((n) => n.id !== target.id && n.position.x < target.position.x).sort(byPosition)
  const free = left.filter((n) => !edges.some((e) => e.source === n.id))
  return free.at(-1) ?? left.at(-1) ?? nodes.find((n) => n.id !== target.id && n.data.node_type === 'trigger') ?? null
}

// The one thing to do next. Returns null when there is nothing to fix.
//   { kind: "connect" | "fill" | "fix" | "workflow", nodeId, fromId?, label, fromLabel?, field?, message }
// Real mistakes and missing wires come before empty fields, whole-workflow
// problems first, then steps from left to right. Within one step a missing
// wire comes first, because wiring it often fixes the step's other mistakes.
export function nextStep(validation, nodes, edges, labelOf) {
  const problems = (validation?.problems ?? []).filter(isBlocking)
  if (problems.length === 0) return null
  const order = new Map([...nodes].sort(byPosition).map((n, i) => [n.id, i]))
  const urgent = (p) => p.level === 'error' || p.code === 'orphan'
  const rank = (p) =>
    (urgent(p) ? 0 : 10000) + (p.node_id ? 2 * (1 + (order.get(p.node_id) ?? 900)) : 0) + (p.code === 'orphan' ? 0 : 1)
  const first = [...problems].sort((a, b) => rank(a) - rank(b))[0]
  const node = nodes.find((n) => n.id === first.node_id)
  const label = node ? labelOf(node) : null

  if (first.code === 'orphan' && node) {
    const from = likelySource(node, nodes, edges)
    return { kind: 'connect', nodeId: node.id, fromId: from?.id, label, fromLabel: from ? labelOf(from) : null, message: first.message }
  }
  if (first.level === 'todo' && first.code === 'field' && node) {
    return { kind: 'fill', nodeId: node.id, label, field: first.field, message: first.message }
  }
  if (!node) return { kind: 'workflow', message: first.message }
  return { kind: 'fix', nodeId: node.id, label, message: first.message }
}

// How many steps still need something.
export function stepsNeedingWork(validation) {
  return new Set((validation?.problems ?? []).filter((p) => isBlocking(p) && p.node_id).map((p) => p.node_id)).size
}