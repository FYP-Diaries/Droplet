// Node-type definitions drive the palette and the form drawer.
// They change only when the backend changes, so one fetch per page load is enough.
import { api } from '@/services/api'

let cached = null

export function getNodeTypes() {
  if (!cached) cached = api('/api/node-types').catch((err) => {
    cached = null
    throw err
  })
  return cached
}

export function validateNodeConfig(typeId, config, upstream) {
  return api(`/api/node-types/${encodeURIComponent(typeId)}/validate`, {
    method: 'POST',
    body: { config, upstream },
  })
}