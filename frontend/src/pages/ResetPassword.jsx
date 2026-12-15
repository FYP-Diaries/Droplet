// Password reset by emailed code (Supabase's built-in recovery):
//   1. enter email -> Supabase emails a code
//   2. enter the code -> Supabase signs the user in for recovery
//   3. choose a new password -> saved, then on to the app
import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import AuthCard from '@/components/auth/AuthCard'
import EmailField from '@/components/auth/EmailField'
import PasswordChecklist from '@/components/auth/PasswordChecklist'
import { Button, Notice, TextField } from '@/components/ui'
import { authMessage, emailProblem, passwordProblem } from '@/lib/authErrors'
import { supabase } from '@/lib/supabase'


export default function ResetPasswordPage() {
  const navigate = useNavigate()
  const [step, setStep] = useState('email') // email -> code -> password
  const [email, setEmail] = useState('')
  const [code, setCode] = useState('')
  const [password, setPassword] = useState('')
  const [confirm, setConfirm] = useState('')
  const [errors, setErrors] = useState({})
  const [formError, setFormError] = useState('')
  const [loading, setLoading] = useState(false)

  async function run(check, action) {
    const next = check()
    setErrors(next)
    setFormError('')
    if (Object.keys(next).length) return
    setLoading(true)
    const { error } = await action()
    setLoading(false)
    return error ? (setFormError(authMessage(error)), false) : true
  }

  async function sendCode(e) {
    e.preventDefault()
    const ok = await run(
      () => (emailProblem(email) ? { email: emailProblem(email) } : {}),
      () => supabase.auth.resetPasswordForEmail(email.trim()),
    )
    if (ok) setStep('code')
  }

  async function checkCode(e) {
    e.preventDefault()
    const ok = await run(
      () => (code.trim() ? {} : { code: 'Enter the code from the email.' }),
      () => supabase.auth.verifyOtp({ email: email.trim(), token: code.trim(), type: 'recovery' }),
    )
    if (ok) setStep('password')
  }

  async function savePassword(e) {
    e.preventDefault()
    const ok = await run(
      () => {
        const next = {}
        if (passwordProblem(password)) next.password = passwordProblem(password)
        if (confirm !== password) next.confirm = "The passwords don't match."
        return next
      },
      () => supabase.auth.updateUser({ password }),
    )
    if (ok) navigate('/home', { replace: true })
  }

  const footer = <Link className="font-semibold text-accent underline-offset-4 hover:underline" to="/login">Back to log in</Link>

  if (step === 'email') {
    return (
      <AuthCard title="Reset your password" subtitle="We'll email you a code." footer={footer}>
        <form className="space-y-4" onSubmit={sendCode} noValidate>
          {formError && <Notice tone="error">{formError}</Notice>}
          <EmailField
            value={email}
            onChange={(e) => {
              setEmail(e.target.value)
              if (errors.email) setErrors((o) => ({ ...o, email: emailProblem(e.target.value) }))
            }}
            onBlur={() => setErrors((o) => ({ ...o, email: emailProblem(email) }))}
            error={errors.email}
            onAccept={setEmail}
          />
          <Button type="submit" className="w-full" loading={loading}>Send code</Button>
        </form>
      </AuthCard>
    )
  }

  if (step === 'code') {
    return (
      <AuthCard title="Enter your code" subtitle={`If ${email.trim()} has an account, a code is on its way.`} footer={footer}>
        <form className="space-y-4" onSubmit={checkCode} noValidate>
          {formError && <Notice tone="error">{formError}</Notice>}
          <TextField label="Code" inputMode="numeric" autoComplete="one-time-code" value={code} onChange={(e) => setCode(e.target.value)} error={errors.code} />
          <Button type="submit" className="w-full" loading={loading}>Continue</Button>
          <Button type="button" variant="link" className="w-full" onClick={sendCode} disabled={loading}>Send a new code</Button>
        </form>
      </AuthCard>
    )
  }

  return (
    <AuthCard title="Choose a new password" footer={footer}>
      <form className="space-y-4" onSubmit={savePassword} noValidate>
        {formError && <Notice tone="error">{formError}</Notice>}
        <div className="space-y-1">
          <TextField
            label="New password"
            type="password"
            autoComplete="new-password"
            value={password}
            onChange={(e) => {
              setPassword(e.target.value)
              if (errors.password) setErrors((o) => ({ ...o, password: passwordProblem(e.target.value) }))
            }}
            onBlur={() => setErrors((o) => ({ ...o, password: passwordProblem(password) }))}
            error={errors.password}
          />
          <PasswordChecklist value={password} />
        </div>
        <TextField
          label="Type it again"
          type="password"
          autoComplete="new-password"
          value={confirm}
          onChange={(e) => {
            setConfirm(e.target.value)
            if (errors.confirm) setErrors((o) => ({ ...o, confirm: e.target.value === password ? '' : "The passwords don't match." }))
          }}
          onBlur={() => setErrors((o) => ({ ...o, confirm: confirm && confirm !== password ? "The passwords don't match." : '' }))}
          error={errors.confirm}
        />
        <Button type="submit" className="w-full" loading={loading}>Save password</Button>
      </form>
    </AuthCard>
  )
}