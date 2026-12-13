// Calls the FastAPI backend with the user's Supabase token attached.
// The backend reads the user from this token, so no user id is ever sent by hand.
import { supabase } from '@/lib/supabase'

const API_URL = import.meta.env.VITE_API_URL ?? 'http://localhost:8000'

export class ApiError extends Error {
  constructor(status, message) {
    super(message)
    this.status = status
  }
}

export async function api(path, { method = 'GET', body } = {}) {
  const { data } = await supabase.auth.getSession()
  const headers = { 'Content-Type': 'application/json' }
  if (data.session) headers.Authorization = `Bearer ${data.session.access_token}`

  let res
  try {
    res = await fetch(`${API_URL}${path}`, {
      method,
      headers,
      body: body === undefined ? undefined : JSON.stringify(body),
    })
  } catch {
    throw new ApiError(0, 'Droplet could not reach its server. Check your connection and try again.')
  }

  const payload = res.status === 204 ? null : await res.json().catch(() => null)
  if (!res.ok) {
    // detail is a sentence, or { message, title, what_to_do } from the error catalogue.
    const raw = payload?.detail
    const detail =
      typeof raw === 'string' ? raw : typeof raw?.message === 'string' ? raw.message : 'Something went wrong. Please try again.'
    const err = new ApiError(res.status, detail)
    if (raw && typeof raw === 'object') err.info = raw
    throw err
  }
  return payload
}