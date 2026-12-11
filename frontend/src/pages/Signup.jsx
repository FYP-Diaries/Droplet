// Create an account. Supabase emails a confirmation link; login works only after it is clicked.
// The profile row is created in the database when the account is created (Ifra's table trigger).
import { useState } from 'react'
import { Link, Navigate } from 'react-router-dom'
import AuthCard from '@/components/auth/AuthCard'
import { Button, Notice, TextField } from '@/components/ui'
import { useAuth } from '@/context/AuthContext'
import { authMessage, isEmail, passwordProblem, PASSWORD_MIN } from '@/lib/authErrors'
import { supabase } from '@/lib/supabase'


export default function SignUpPage() {
  const { user } = useAuth()
  const [form, setForm] = useState({ fullName: '', email: '', password: '', confirm: '' })
  const [errors, setErrors] = useState({})
  const [formError, setFormError] = useState('')
  const [sentTo, setSentTo] = useState('')
  const [loading, setLoading] = useState(false)

  if (user) return <Navigate to="/workflows" replace />

  const set = (key) => (e) => {
    const value = e.target.value
    const next = { ...form, [key]: value }
    setForm(next)
    // Inline checks while typing: the password rule, and the match once both are filled.
    if (key === 'password' || key === 'confirm') {
      setErrors((old) => ({
        ...old,
        password: next.password ? passwordProblem(next.password) : '',
        confirm: next.confirm && next.confirm !== next.password ? 'The passwords do not match.' : '',
      }))
    }
  }

  async function onSubmit(e) {
    e.preventDefault()
    const next = {}
    if (!form.fullName.trim()) next.fullName = 'Enter your name.'
    if (!isEmail(form.email)) next.email = 'Enter a valid email address.'
    if (passwordProblem(form.password)) next.password = passwordProblem(form.password)
    if (form.confirm !== form.password) next.confirm = 'The passwords do not match.'
    setErrors(next)
    setFormError('')
    if (Object.keys(next).length) return

    setLoading(true)
    const { data, error } = await supabase.auth.signUp({
      email: form.email.trim(),
      password: form.password,
      options: {
        data: {
          full_name: form.fullName.trim(),
          timezone: Intl.DateTimeFormat().resolvedOptions().timeZone,
        },
        emailRedirectTo: `${window.location.origin}/login`,
      },
    })
    setLoading(false)
    if (error) return setFormError(authMessage(error))
    // With email confirmation on, Supabase returns a user with no identities
    // when the email is already registered, instead of an error.
    if (data.user && data.user.identities?.length === 0) {
      return setFormError('An account with this email already exists. Try logging in instead.')
    }
    setSentTo(form.email.trim())
  }

  if (sentTo) {
    return (
      <AuthCard title="Check your email" footer={<Link className="font-semibold text-accent underline-offset-4 hover:underline" to="/login">Back to log in</Link>}>
        <Notice tone="success">
          We sent a confirmation link to <strong>{sentTo}</strong>. Click it, then log in.
        </Notice>
      </AuthCard>
    )
  }

  return (
    <AuthCard
      title="Create your account"
      subtitle="Build automations without writing code."
      footer={
        <>
          Already have an account? <Link className="font-semibold text-accent underline-offset-4 hover:underline" to="/login">Log in</Link>
        </>
      }
    >
      <form className="space-y-4" onSubmit={onSubmit} noValidate>
        {formError && <Notice tone="error">{formError}</Notice>}
        <TextField label="Your name" autoComplete="name" value={form.fullName} onChange={set('fullName')} error={errors.fullName} />
        <TextField label="Email" type="email" autoComplete="email" value={form.email} onChange={set('email')} error={errors.email} />
        <TextField
          label="Password"
          type="password"
          autoComplete="new-password"
          value={form.password}
          onChange={set('password')}
          error={errors.password}
          hint={`At least ${PASSWORD_MIN} characters.`}
        />
        <TextField label="Type the password again" type="password" autoComplete="new-password" value={form.confirm} onChange={set('confirm')} error={errors.confirm} />
        <Button type="submit" className="w-full" loading={loading}>Create account</Button>
      </form>
    </AuthCard>
  )
}