// Finds wires with a problem, so the canvas can draw them red:
//   * part of a circle (the workflow would never finish)
//   * going into the start step
//   * leaving a step from an exit it doesn't have
//   * pointing at a step that no longer exists
// Returns { [edgeId]: "plain sentence" }.
export function wireProblems(nodes, edges, definitionFor) {
  const byId = new Map(nodes.map((n) => [n.id, n]))
  const out = new Map()
  for (const e of edges) {
    if (!out.has(e.source)) out.set(e.source, [])
    out.get(e.source).push(e.target)
  }
  // Can `from` reach `to` by following wires?
  const reaches = (from, to) => {
    const seen = new Set()
    const stack = [from]
    while (stack.length) {
      const id = stack.pop()
      if (id === to) return true
      if (seen.has(id)) continue
      seen.add(id)
      stack.push(...(out.get(id) ?? []))
    }
    return false
  }
  const problems = {}
  for (const e of edges) {
    const source = byId.get(e.source)
    const target = byId.get(e.target)
    if (!source || !target) {
      problems[e.id] = 'This wire points to a step that was deleted. Click it and press Delete.'
    } else if (target.data.node_type === 'trigger') {
      problems[e.id] = 'Nothing can come before the start step. Click this wire and press Delete.'
    } else if (reaches(e.target, e.source)) {
      problems[e.id] = 'This wire makes a loop, so the workflow would never finish. Delete one of the red wires.'
    } else {
      const handles = definitionFor(source)?.output_handles
      if (handles && !handles.includes(e.sourceHandle || 'main'))
        problems[e.id] = 'This wire leaves from an exit the step doesn\'t have. Delete it and draw it again.'
    }
  }
  return problems
}