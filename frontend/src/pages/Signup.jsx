// Create an account. Supabase emails a confirmation link; login works only after it is clicked.
// The profile row is created in the database when the account is created (Ifra's table trigger).
//
// Checks (lead, 15 Dec): each field is checked when the user leaves it, and once
// flagged it is re-checked as they type, so the message clears as soon as it's fixed.
// The password shows a live checklist from the moment the field is focused.
// Submitting checks everything and puts the cursor in the first field to fix.
import { useRef, useState } from 'react'
import { Link, Navigate } from 'react-router-dom'
import AuthCard from '@/components/auth/AuthCard'
import EmailField from '@/components/auth/EmailField'
import PasswordChecklist from '@/components/auth/PasswordChecklist'
import { Button, Notice, TextField } from '@/components/ui'
import { useAuth } from '@/context/AuthContext'
import { authMessage, emailProblem, nameProblem, passwordProblem } from '@/lib/authErrors'
import { afterLogin } from '@/lib/onboarding'
import { supabase } from '@/lib/supabase'
import useFieldChecks from '@/lib/useFieldChecks'

const CHECKS = {
  fullName: (v) => nameProblem(v),
  email: (v) => emailProblem(v),
  password: (v) => passwordProblem(v),
  confirm: (v, all) => (!v ? 'Type your password again.' : v !== all.password ? "The passwords don't match." : ''),
}

export default function SignUpPage() {
  const { user } = useAuth()
  const form = useRef(null)
  const f = useFieldChecks({ fullName: '', email: '', password: '', confirm: '' }, CHECKS)
  const [showRules, setShowRules] = useState(false)
  const [formError, setFormError] = useState('')
  const [sentTo, setSentTo] = useState('')
  const [loading, setLoading] = useState(false)

  if (user) return <Navigate to={afterLogin(user)} replace />

  async function onSubmit(e) {
    e.preventDefault()
    setFormError('')
    const firstBad = f.checkAll()
    if (firstBad) {
      if (firstBad === 'password') setShowRules(true)
      form.current?.querySelector(`[name="${firstBad}"]`)?.focus()
      return
    }

    setLoading(true)
    const { data, error } = await supabase.auth.signUp({
      email: f.values.email.trim(),
      password: f.values.password,
      options: {
        data: {
          full_name: f.values.fullName.trim(),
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
    setSentTo(f.values.email.trim())
  }

  if (sentTo) {
    return (
      <AuthCard title="Check your email" footer={<Link className="font-semibold text-accent underline-offset-4 hover:underline" to="/login">Back to log in</Link>}>
        <Notice tone="success">
          We sent a confirmation link to <strong>{sentTo}</strong>. Click it, then log in. A few quick questions will help Droplet suggest where to start.
        </Notice>
      </AuthCard>
    )
  }

  return (
    <AuthCard
      title="Create your account"
      subtitle="It takes a minute. No credit card, no code."
      footer={
        <>
          Already have an account? <Link className="font-semibold text-accent underline-offset-4 hover:underline" to="/login">Log in</Link>
        </>
      }
    >
      <form ref={form} className="space-y-4" onSubmit={onSubmit} noValidate>
        {formError && <Notice tone="error">{formError}</Notice>}
        <TextField
          label="Your name"
          name="fullName"
          autoComplete="name"
          value={f.values.fullName}
          onChange={f.change('fullName')}
          onBlur={f.blur('fullName')}
          error={f.errors.fullName}
        />
        <EmailField
          value={f.values.email}
          onChange={f.change('email')}
          onBlur={f.blur('email')}
          error={f.errors.email}
          onAccept={(email) => f.set('email', email)}
        />
        <div className="space-y-1">
          <TextField
            label="Password"
            name="password"
            type="password"
            autoComplete="new-password"
            value={f.values.password}
            onChange={f.change('password')}
            onFocus={() => setShowRules(true)}
            onBlur={f.blur('password')}
            error={f.errors.password}
          />
          {(showRules || f.values.password) && <PasswordChecklist value={f.values.password} />}
        </div>
        <TextField
          label="Type the password again"
          name="confirm"
          type="password"
          autoComplete="new-password"
          value={f.values.confirm}
          onChange={f.change('confirm')}
          onBlur={f.blur('confirm')}
          error={f.errors.confirm}
        />
        <Button type="submit" className="w-full" loading={loading}>Create account</Button>
      </form>
    </AuthCard>
  )
}