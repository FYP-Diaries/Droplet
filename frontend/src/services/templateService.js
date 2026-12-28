// Templates live in JSON files on the backend (Baseline 2.3).
import { api } from '@/services/api'
import { appName } from '@/lib/apps'

export const listTemplates = () => api('/api/templates')

// "Slack and Notion", or "No apps needed", from the template's steps.
export function appsInWords(template) {
  const providers = new Set((template.graph?.nodes ?? []).map((n) => n.provider).filter(Boolean))
  const names = [...providers].map((p) => (p === 'portal' ? 'your university portal' : (appName(p) ?? p)))
  if (names.length === 0) return 'No apps needed'
  if (names.length === 1) return names[0]
  return `${names.slice(0, -1).join(', ')} and ${names.at(-1)}`
}