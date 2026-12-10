// Templates live in a JSON file on the backend (Baseline 2.3).
import { api } from '@/services/api'

export const listTemplates = () => api('/api/templates')

const APP_NAMES = {
  slack: 'Slack',
  notion: 'Notion',
  gmail: 'Gmail',
  google_calendar: 'Google Calendar',
  google_drive: 'Google Drive',
  google_sheets: 'Google Sheets',
}

// "Slack and Notion", or "No apps needed", from the template's steps.
export function appsInWords(template) {
  const providers = new Set((template.graph?.nodes ?? []).map((n) => n.provider).filter(Boolean))
  const names = [...providers].map((p) => APP_NAMES[p] ?? p)
  if (names.length === 0) return 'No apps needed'
  if (names.length === 1) return names[0]
  return `${names.slice(0, -1).join(', ')} and ${names.at(-1)}`
}