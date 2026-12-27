// The user's connected app accounts (Connected apps page, step forms).
// Tokens never reach the browser: these calls only see account names and status.
import { api } from '@/services/api'

export const listConnections = () => api('/api/connections')

export const disconnect = (connectionId) => api(`/api/connections/${encodeURIComponent(connectionId)}`, { method: 'DELETE' })

// Sends the browser to the app's sign-in page. The app sends the user back to
// returnTo (a path on Droplet) with ?connected=<sign-in> or ?error=<message>.
export async function connect(signIn, returnTo = '/apps') {
  const { url } = await api(`/api/connections/${encodeURIComponent(signIn)}/start`, { method: 'POST', body: { return_to: returnTo } })
  window.location.assign(url)
}

// Trello sends its sign-in back to the browser (/apps/trello#token=...), not to
// the backend, so the page posts it on. Returns the saved account and return_to.
export const finishTrello = (state, token) => api('/api/connections/trello/token', { method: 'POST', body: { state, token } })