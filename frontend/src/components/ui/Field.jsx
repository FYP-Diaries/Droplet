// A labelled input with its hint or inline error underneath.
// Inputs are "hold" pieces (flat border). An error turns the border and message red,
// and the message is linked to the input so screen readers read it too.
import { useId } from 'react'

const INPUT =
  'hold w-full bg-card px-3 py-2 text-base text-ink placeholder:text-ink-muted/70 hover:border-ink-muted focus-visible:outline-2 focus-visible:outline-accent'

export function Field({ label, hint, error, children }) {
  const id = useId()
  const msgId = `${id}-msg`
  const control = children({
    id,
    'aria-invalid': error ? true : undefined,
    'aria-describedby': error || hint ? msgId : undefined,
    className: `${INPUT} ${error ? '!border-error' : ''}`,
  })
  return (
    <div className="space-y-1">
      <label htmlFor={id} className="block text-sm font-semibold text-ink">
        {label}
      </label>
      {control}
      {(error || hint) && (
        <p id={msgId} className={`text-xs ${error ? 'text-error' : 'text-ink-muted'}`}>
          {error || hint}
        </p>
      )}
    </div>
  )
}

export function TextField({ label, hint, error, ...inputProps }) {
  return (
    <Field label={label} hint={hint} error={error}>
      {(a11y) => <input {...inputProps} {...a11y} />}
    </Field>
  )
}