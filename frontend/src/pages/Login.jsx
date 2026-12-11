// Log in with email and password. If the email is not confirmed yet, offer to resend the link.
import { useState } from 'react'
import { Link, Navigate, useLocation, useNavigate } from 'react-router-dom'
import AuthCard from '@/components/auth/AuthCard'
import { Button, Notice, TextField } from '@/components/ui'
import { useAuth } from '@/context/AuthContext'
import { authMessage, isEmail } from '@/lib/authErrors'
import { supabase } from '@/lib/supabase'

export default function LoginPage() {
  const { user } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [errors, setErrors] = useState({})
  const [formError, setFormError] = useState('')
  const [unconfirmed, setUnconfirmed] = useState(false)
  const [notice, setNotice] = useState(location.state?.notice ?? '')
  const [loading, setLoading] = useState(false)

  const goTo = location.state?.from ?? '/workflows'
  if (user) return <Navigate to={goTo} replace />

  async function onSubmit(e) {
    e.preventDefault()
    const next = {}
    if (!isEmail(email)) next.email = 'Enter a valid email address.'
    if (!password) next.password = 'Enter your password.'
    setErrors(next)
    setFormError('')
    setNotice('')
    setUnconfirmed(false)
    if (Object.keys(next).length) return

    setLoading(true)
    const { error } = await supabase.auth.signInWithPassword({ email: email.trim(), password })
    setLoading(false)
    if (error) {
      setUnconfirmed(/email not confirmed/i.test(error.message))
      setFormError(authMessage(error))
      return
    }
    navigate(goTo, { replace: true })
  }

  async function resendConfirmation() {
    setLoading(true)
    const { error } = await supabase.auth.resend({
      type: 'signup',
      email: email.trim(),
      options: { emailRedirectTo: `${window.location.origin}/login` },
    })
    setLoading(false)
    if (error) setFormError(authMessage(error))
    else {
      setFormError('')
      setUnconfirmed(false)
      setNotice('We sent a new confirmation link. Check your inbox.')
    }
  }

  return (
    <AuthCard
      title="Log in"
      subtitle="Welcome back to your automations."
      footer={
        <>
          New to Droplet? <Link className="font-semibold text-accent underline-offset-4 hover:underline" to="/signup">Create an account</Link>
        </>
      }
    >
      <form className="space-y-4" onSubmit={onSubmit} noValidate>
        {notice && <Notice tone="success">{notice}</Notice>}
        {formError && (
          <Notice tone="error">
            {formError}
            {unconfirmed && (
              <Button type="button" variant="link" className="mt-1 block" onClick={resendConfirmation} loading={loading}>
                Send the link again
              </Button>
            )}
          </Notice>
        )}
        <TextField label="Email" type="email" autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} error={errors.email} />
        <TextField label="Password" type="password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} error={errors.password} />
        <div className="text-right text-sm">
          <Link className="font-semibold text-accent underline-offset-4 hover:underline" to="/reset-password">Forgot your password?</Link>
        </div>
        <Button type="submit" className="w-full" loading={loading}>Log in</Button>
      </form>
    </AuthCard>
  )
}
