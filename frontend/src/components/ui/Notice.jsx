// A one-line message box for form-level results: errors, confirmations, info.
const TONES = {
  info: 'bg-mist text-ink border-line',
  success: 'bg-success-tint text-success border-success/30',
  error: 'bg-error-tint text-error border-error/30',
}

export default function Notice({ tone = 'info', children }) {
  return (
    <div role={tone === 'error' ? 'alert' : 'status'} className={`rounded-md border px-3 py-2 text-sm ${TONES[tone]}`}>
      {children}
    </div>
  )
}