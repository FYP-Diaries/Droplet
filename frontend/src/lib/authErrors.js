// Turns Supabase Auth errors into plain sentences. Unknown errors get a safe default.

// Password rules (lead, 15 Dec). Set the same rules in Supabase so the server agrees:
// Authentication > Providers > Email > Password requirements = lowercase, uppercase,
// digits and symbols, and Minimum password length = 8.
export const PASSWORD_MIN = 8
export const PASSWORD_RULES = [
  { id: 'length', label: `At least ${PASSWORD_MIN} characters`, short: 'more characters', test: (v) => v.length >= PASSWORD_MIN },
  { id: 'upper', label: 'An uppercase letter (A–Z)', short: 'an uppercase letter', test: (v) => /[A-Z]/.test(v) },
  { id: 'lower', label: 'A lowercase letter (a–z)', short: 'a lowercase letter', test: (v) => /[a-z]/.test(v) },
  { id: 'number', label: 'A number (0–9)', short: 'a number', test: (v) => /[0-9]/.test(v) },
  { id: 'symbol', label: 'A symbol, like ! ? # or @', short: 'a symbol, like ! ? # or @', test: (v) => /[^A-Za-z0-9\s]/.test(v) },
]

// '' when the password meets every rule, otherwise one plain sentence.
export function passwordProblem(value) {
  const missing = PASSWORD_RULES.filter((r) => !r.test(value ?? ''))
  if (missing.length === 0) return ''
  if (!value) return 'Choose a password.'
  return missing.length === 1
    ? `Almost there: add ${missing[0].short}.`
    : 'Your password needs everything on the list below.'
}

// Names: 2 to 50 characters, letters (any language), spaces, hyphens and apostrophes.
export function nameProblem(value) {
  const name = (value ?? '').trim()
  if (!name) return 'Enter your name.'
  if (name.length < 2 || name.length > 50 || !/^[\p{L}][\p{L} '-]*$/u.test(name)) return 'Use letters only, 2 to 50 characters.'
  return ''
}

export function emailProblem(value) {
  const email = (value ?? '').trim()
  if (!email) return 'Enter your email address.'
  if (!isEmail(email)) return "That doesn't look like an email address. It should look like name@example.com."
  return ''
}

// "name@gmial.com" -> "name@gmail.com". Only for close misspellings of common providers.
const COMMON_DOMAINS = ['gmail.com', 'yahoo.com', 'hotmail.com', 'outlook.com', 'icloud.com', 'live.com', 'aol.com', 'protonmail.com']
function distance(a, b) {
  const d = Array.from({ length: a.length + 1 }, (_, i) => [i, ...Array(b.length).fill(0)])
  for (let j = 1; j <= b.length; j++) d[0][j] = j
  for (let i = 1; i <= a.length; i++)
    for (let j = 1; j <= b.length; j++)
      d[i][j] = Math.min(d[i - 1][j] + 1, d[i][j - 1] + 1, d[i - 1][j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1))
  return d[a.length][b.length]
}
export function emailSuggestion(value) {
  const email = (value ?? '').trim().toLowerCase()
  const at = email.lastIndexOf('@')
  if (at < 1) return ''
  const domain = email.slice(at + 1)
  if (!domain || COMMON_DOMAINS.includes(domain)) return ''
  const best = COMMON_DOMAINS.map((d) => [d, distance(domain, d)]).sort((x, y) => x[1] - y[1])[0]
  return best && best[1] > 0 && best[1] <= 2 ? `${email.slice(0, at)}@${best[0]}` : ''
}

const MESSAGES = [
  [/invalid login credentials/i, 'That email and password do not match. Check them and try again.'],
  [/email not confirmed/i, 'Please confirm your email first. Check your inbox for the link we sent.'],
  [/user already registered/i, 'An account with this email already exists. Try logging in instead.'],
  [/password should be at least/i, `Your password is too short. Use at least ${PASSWORD_MIN} characters.`],
  [/(token has expired|otp.*expired|invalid.*otp|token.*invalid)/i, 'That code is wrong or has expired. Ask for a new one.'],
  [/rate limit|too many requests|security purposes/i, 'Too many tries. Wait a minute and try again.'],
  [/same.*password|different from the old/i, 'Choose a password different from your old one.'],
  [/failed to fetch|network/i, 'Droplet could not reach the sign-in service. Check your connection.'],
]

export function authMessage(error) {
  const text = error?.message ?? ''
  const hit = MESSAGES.find(([pattern]) => pattern.test(text))
  return hit ? hit[1] : 'Something went wrong. Please try again.'
}

export const isEmail = (value) => /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(value.trim())