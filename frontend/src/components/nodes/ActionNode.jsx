// An app action, such as "Send a Slack message". One way in, one way out.
// StepNode shows the app's logo and name; this adds the first words of the message.
import StepNode from '@/components/nodes/StepNode'

// A form value is plain text, or a list of pieces where chips show as [result].
function preview(value) {
  if (typeof value === 'string') return value
  if (!Array.isArray(value)) return ''
  return value.map((p) => (p.chip ? `[${p.chip.output.replaceAll('_', ' ')}]` : p.text ?? '')).join('')
}

export default function ActionNode(props) {
  const { config } = props.data
  const text = preview(config?.message ?? config?.text ?? config?.title ?? '')
  const detail = text ? `“${text}”` : null
  return <StepNode {...props} exits={['main']} detail={detail} />
}