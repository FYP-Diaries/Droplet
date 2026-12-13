// An app action, such as "Send a Slack message". One way in, one way out.
// Shows which app it uses and, once set, the first words of its message.
import StepNode from '@/components/nodes/StepNode'

const APP_WORDS = {
  slack: 'Slack',
  notion: 'Notion',
  gmail: 'Gmail',
  google_calendar: 'Google Calendar',
  google_drive: 'Google Drive',
  google_sheets: 'Google Sheets',
}

// A form value is plain text, or a list of pieces where chips show as [result].
function preview(value) {
  if (typeof value === 'string') return value
  if (!Array.isArray(value)) return ''
  return value.map((p) => (p.chip ? `[${p.chip.output.replaceAll('_', ' ')}]` : p.text ?? '')).join('')
}

export default function ActionNode(props) {
  const { provider, config } = props.data
  const text = preview(config?.message ?? config?.text ?? config?.title ?? '')
  const detail = text ? `“${text}”` : APP_WORDS[provider] ?? null
  return <StepNode {...props} exits={['main']} detail={detail} />
}