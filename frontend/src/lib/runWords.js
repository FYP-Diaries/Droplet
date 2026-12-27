// Turning run data into words people read: dates, durations, triggers, states.

const RUN_STATE = {
  queued: 'Waiting to start',
  running: 'Running',
  success: 'Finished',
  failed: 'Failed',
  cancelled: 'Cancelled',
  timed_out: 'Took too long',
  skipped: 'Skipped',
}
export const stateWords = (status) => RUN_STATE[status] ?? status

const TRIGGER = { manual: 'Run by hand', schedule: 'On a schedule', app: 'App event', app_event: 'App event', webhook: 'App event', poll: 'App event' }
export const triggerWords = (type) => TRIGGER[type] ?? 'Run by hand'

export function whenWords(iso) {
  if (!iso) return '—'
  const d = new Date(iso)
  const today = new Date()
  const sameDay = d.toDateString() === today.toDateString()
  const time = d.toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' })
  return sameDay ? `Today, ${time}` : `${d.toLocaleDateString([], { day: 'numeric', month: 'short' })}, ${time}`
}

export function durationWords(ms) {
  if (ms === null || ms === undefined) return '—'
  if (ms < 1000) return `${ms} ms`
  const s = ms / 1000
  if (s < 60) return `${s.toFixed(1)} s`
  return `${Math.floor(s / 60)} min ${Math.round(s % 60)} s`
}

// "channel_id" -> "Channel id"
export const keyWords = (key) => {
  const words = String(key).replace(/_/g, ' ')
  return words.charAt(0).toUpperCase() + words.slice(1)
}