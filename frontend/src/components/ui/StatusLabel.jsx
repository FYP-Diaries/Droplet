// A status word in Plex Mono, used for workflow and run states.
// Colour is never the only signal: the word itself always says the state.
const TONES = {
  neutral: 'bg-mist text-ink',
  info: 'bg-mist text-accent-pressed',
  success: 'bg-success-tint text-success',
  warning: 'bg-warning-tint text-warning',
  error: 'bg-error-tint text-error',
}

// Workflow strip (Draft -> Configured -> Valid -> Ran / Active) and run states (Baseline 2.6).
const STATUS_TONE = {
  draft: 'neutral',
  configured: 'info',
  valid: 'success',
  active: 'success',
  ran: 'success',
  queued: 'neutral',
  running: 'info',
  success: 'success',
  failed: 'error',
  cancelled: 'warning',
  timed_out: 'error',
  skipped: 'warning',
}

export default function StatusLabel({ status, tone, children }) {
  const resolved = tone ?? STATUS_TONE[status] ?? 'neutral'
  const text = children ?? String(status ?? '').replace('_', ' ')
  return (
    <span className={`inline-block rounded-full px-2.5 py-0.5 font-mono text-xs font-semibold uppercase tracking-wide ${TONES[resolved]}`}>
      {text}
    </span>
  )
}