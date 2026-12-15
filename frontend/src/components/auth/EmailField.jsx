// The email field used on sign up, log in and reset: checked when the user leaves
// it, with a one-click fix for common typos ("Did you mean name@gmail.com?").
import { TextField } from '@/components/ui'
import { emailSuggestion } from '@/lib/authErrors'

export default function EmailField({ value, onChange, onBlur, error, onAccept }) {
  const suggestion = emailSuggestion(value)
  return (
    <div className="space-y-1">
      <TextField label="Email" name="email" type="email" autoComplete="email" value={value} onChange={onChange} onBlur={onBlur} error={error} />
      {suggestion && !error && (
        <p className="text-xs text-ink-muted">
          Did you mean{' '}
          <button type="button" className="cursor-pointer font-semibold text-accent underline-offset-4 hover:underline" onClick={() => onAccept(suggestion)}>
            {suggestion}
          </button>
          ?
        </p>
      )}
    </div>
  )
}