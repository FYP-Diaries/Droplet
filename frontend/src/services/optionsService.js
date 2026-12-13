// Choices for dropdowns filled from a connected app, e.g. the Slack channel list.
import { api } from '@/services/api'

export function getOptions(source, connectionId) {
  const query = connectionId ? `?connection_id=${encodeURIComponent(connectionId)}` : ''
  return api(`/api/options/${encodeURIComponent(source)}${query}`).then((r) => r.options)
}

export const listApps = () => api('/api/apps')