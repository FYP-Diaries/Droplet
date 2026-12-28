// The five kinds of step on the canvas. Each one uses the StepNode card and
// says what is different about its kind: whether wires can come in, which
// exits it has, and one line of detail. NODE_TYPES is what React Flow needs.
import StepNode from '@/components/nodes/StepNode'

// The trigger: where every run starts. It is always the first step, so
// nothing can wire into it, and a workflow has exactly one (Baseline 2.4).
// For 12 December the only trigger is "When you press Run".
export function TriggerNode(props) {
  const manual = (props.data.action_name ?? 'manual') === 'manual'
  return <StepNode {...props} hasInput={false} exits={['main']} detail={manual ? 'Starts when you press Run' : null} />
}

// An app action, such as "Send a Slack message". One way in, one way out.
// StepNode shows the app's logo and name; this adds the first words of the message.
// A form value is plain text, or a list of pieces where chips show as [result].
function preview(value) {
  if (typeof value === 'string') return value
  if (!Array.isArray(value)) return ''
  return value.map((p) => (p.chip ? `[${p.chip.output.replaceAll('_', ' ')}]` : p.text ?? '')).join('')
}

export function ActionNode(props) {
  const { config } = props.data
  const text = preview(config?.message ?? config?.text ?? config?.title ?? '')
  const detail = text ? `“${text}”` : null
  return <StepNode {...props} exits={['main']} detail={detail} />
}

// If / Else: checks up to 5 rules and sends the run down its Yes or its No
// exit (Baseline 2.5). Shows how many rules it has and whether all or any
// must match.
export function ConditionNode(props) {
  const rules = props.data.config?.rules ?? []
  const match = props.data.config?.match === 'any' ? 'any' : 'all'
  const detail =
    rules.length === 0 ? 'No rules yet' : rules.length === 1 ? '1 rule' : `${rules.length} rules, ${match} must match`
  return <StepNode {...props} exits={['true', 'false']} detail={detail} />
}

// For each item: repeats the steps on its "Each item" exit once per item in a
// list, then carries on from "Done" (engine: services/engine/loops.py).
export function LoopNode(props) {
  return <StepNode {...props} exits={['each', 'done']} detail="Repeats for each item in a list" />
}

// AI agent: asks the AI model to read or write text, and passes its answer to
// later steps (engine: services/engine/agent.py).
export function AINode(props) {
  return <StepNode {...props} exits={['main']} detail="Writes or reads text with AI" />
}

// node_type (from the catalogue) -> the component that draws it.
export const NODE_TYPES = {
  trigger: TriggerNode,
  action: ActionNode,
  condition: ConditionNode,
  loop: LoopNode,
  ai_agent: AINode,
}
