// Turns Supabase Auth errors into plain sentences. Unknown errors get a safe default.

// SRDS: passwords need at least 8 characters. Set the same minimum in Supabase
// (Authentication > Providers > Email > Minimum password length) so the server agrees.
export const PASSWORD_MIN = 8

// Checked as the user types, so the message shows under the field straight away.
export const passwordProblem = (value) =>
  value.length < PASSWORD_MIN ? `Use at least ${PASSWORD_MIN} characters (${value.length} so far).` : ''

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