// Keeps the profile's timezone in step with this browser, once per visit.
// The backend counts the 15 runs a day from midnight in that timezone, so a
// user in Karachi gets a fresh allowance at their own midnight, not UTC's.
// Quiet on purpose: there is no settings page (UI direction v1).
import { api } from '@/services/api'

let done = false

export async function syncTimezone() {
  if (done) return
  done = true
  const timezone = Intl.DateTimeFormat().resolvedOptions().timeZone
  if (!timezone) return
  try {
    const me = await api('/api/auth/me')
    if (me?.timezone !== timezone) await api('/api/auth/timezone', { method: 'PUT', body: { timezone } })
  } catch {
    done = false // try again on the next page
  }
}