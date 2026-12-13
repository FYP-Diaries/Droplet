// How each kind of step looks and is named. Colours come from the tokens in
// index.css (a stripe on the node's left edge, no icons: UI direction v1).
export const KINDS = {
  trigger: { word: 'Trigger', stripe: 'border-l-kind-trigger', group: 'Start' },
  action: { word: 'Action', stripe: 'border-l-kind-action', group: 'Actions' },
  ai_agent: { word: 'AI agent', stripe: 'border-l-kind-ai', group: 'AI' },
  condition: { word: 'If / Else', stripe: 'border-l-kind-condition', group: 'Logic' },
  loop: { word: 'Loop', stripe: 'border-l-kind-loop', group: 'Logic' },
}

// Words shown on the wire ends of a node.
export const HANDLE_WORDS = { main: '', true: 'Yes', false: 'No', each: 'Each item', done: 'Done' }

// The catalogue entry (from GET /api/node-types) for a node on the canvas.
export function typeIdFor({ node_type, provider, action_name }) {
  if (['condition', 'loop', 'ai_agent'].includes(node_type)) return node_type
  if (node_type === 'trigger' && !provider) return `trigger.${action_name || 'manual'}`
  return `${node_type}.${provider}.${action_name}`
}