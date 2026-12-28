// Draws one form field from its definition (GET /api/node-types).
// The drawer never knows which app it is showing: every field is one of the
// kinds below, so a new app action needs a new definition, not new screen code.
import { useEffect, useState } from 'react'
import { Link, useLocation } from 'react-router-dom'
import { Field } from '@/components/ui'
import ChipTextInput from '@/components/drawers/ChipTextInput'
import RulesField from '@/components/drawers/RulesField'
import { connect } from '@/services/connectionService'
import { getOptions } from '@/services/optionsService'

const CONTROL = 'hold w-full bg-card px-3 py-2 text-base text-ink'

function Toggle({ checked, onChange, a11y }) {
  return (
    <button
      type="button"
      role="switch"
      aria-checked={checked}
      id={a11y.id}
      aria-describedby={a11y['aria-describedby']}
      onClick={() => onChange(!checked)}
      className="flex cursor-pointer items-center gap-3 text-sm"
    >
      <span className={`flex h-6 w-11 items-center rounded-full border border-line p-0.5 transition ${checked ? 'bg-accent' : 'bg-card'}`}>
        <span className={`h-4 w-4 rounded-full bg-card shadow-[var(--shadow-soft)] transition ${checked ? 'translate-x-5' : ''}`} />
      </span>
      <span className="font-mono text-xs uppercase">{checked ? 'On' : 'Off'}</span>
    </button>
  )
}

// A dropdown filled from an app (e.g. Slack channels), with loading and error states.
// loadingText and fallbackText come from the catalogue. With a fallback (an
// optional field such as a Drive folder) a failed list is a calm note, not an error.
function RemoteSelect({ source, connectionId, value, onChange, a11y, loadingText, fallbackText }) {
  const [state, setState] = useState({ status: 'loading', options: [], message: '' })
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    let live = true
    getOptions(source, connectionId)
      .then((options) => live && setState({ status: 'ready', options, message: '' }))
      .catch(
        (err) =>
          live &&
          setState({
            status: 'error',
            options: [],
            message: err.info?.what_to_do ? `${err.message} ${err.info.what_to_do}` : err.message,
          }),
      )
    return () => {
      live = false
    }
  }, [source, connectionId, attempt])

  if (state.status === 'loading') {
    return (
      <select {...a11y} disabled className={`${a11y.className} text-ink-muted`}>
        <option>{loadingText ?? 'Loading the list…'}</option>
      </select>
    )
  }
  if (state.status === 'error' && fallbackText) {
    return (
      <div className="space-y-1 rounded-md border border-line bg-paper px-3 py-2 text-sm text-ink" role="status">
        <p>{fallbackText}</p>
        <button
          type="button"
          className="cursor-pointer font-semibold text-accent underline-offset-4 hover:underline"
          onClick={() => {
            setState({ status: 'loading', options: [], message: '' })
            setAttempt((n) => n + 1)
          }}
        >
          Try loading them again
        </button>
      </div>
    )
  }
  if (state.status === 'error') {
    return (
      <div className="space-y-1 rounded-md border border-error/30 bg-error-tint px-3 py-2 text-sm text-error" role="alert">
        <p>{state.message}</p>
        <button
          type="button"
          className="cursor-pointer font-semibold underline-offset-4 hover:underline"
          onClick={() => {
            setState({ status: 'loading', options: [], message: '' })
            setAttempt((n) => n + 1)
          }}
        >
          Try again
        </button>
      </div>
    )
  }
  const known = state.options.some((o) => o.value === value)
  return (
    <select {...a11y} value={value ?? ''} onChange={(e) => onChange(e.target.value)}>
      <option value="" disabled>
        {state.options.length ? 'Choose one' : 'Nothing to choose from yet'}
      </option>
      {value && !known && <option value={value}>The one chosen before (no longer listed)</option>}
      {state.options.map((o) => (
        <option key={o.value} value={o.value}>
          {o.label}
        </option>
      ))}
    </select>
  )
}

// For the demo every app uses Droplet's shared developer account, so there is
// nothing to pick: the field just says which account will be used.
// Which of the user's accounts this step uses. Empty means "my default
// account for this app". With no account yet, a button signs in and comes
// back to this workflow.
function ConnectionPicker({ app, value, onChange, appLabel, a11y }) {
  const location = useLocation()
  const [error, setError] = useState(null)
  if (app === null) return <p className="text-sm text-ink-muted">Checking…</p>
  if (app === 'error' || !app) return <p className="text-sm text-ink-muted">Droplet couldn't check your {appLabel} account just now.</p>
  const accounts = (app.accounts ?? []).filter((a) => a.status === 'connected')
  const via = app.sign_in_name && app.sign_in_name !== app.name ? app.sign_in_name : appLabel
  const signIn = () =>
    connect(app.sign_in, location.pathname).catch((e) => setError(e.message))

  if (accounts.length === 0) {
    return (
      <div className="space-y-1.5">
        <p className="text-sm text-ink-muted">
          {app.accounts?.length ? `Your ${via} sign-in has expired.` : `Connect your ${via} account to use this step.`}
        </p>
        {app.sign_in_ready ? (
          <button type="button" onClick={signIn} className="press cursor-pointer bg-card px-3 py-1.5 text-sm font-semibold text-ink hover:bg-mist">
            {app.accounts?.length ? `Reconnect ${via}` : `Connect ${via}`}
          </button>
        ) : (
          <p className="text-xs text-error">{via} sign-in isn't set up on this server yet.</p>
        )}
        {error && <p className="text-xs text-error">{error}</p>}
      </div>
    )
  }
  if (accounts.length === 1) {
    return (
      <p className="text-sm text-ink">
        {accounts[0].account_label || `Your ${via} account`}{' '}
        <Link to="/apps" className="text-xs text-accent underline-offset-4 hover:underline">
          Manage
        </Link>
      </p>
    )
  }
  return (
    <select {...a11y} className={CONTROL} value={value ?? ''} onChange={(e) => onChange(e.target.value)}>
      <option value="">Default ({accounts.find((a) => a.is_default)?.account_label ?? accounts[0].account_label})</option>
      {accounts.map((a) => (
        <option key={a.connection_id} value={a.connection_id}>
          {a.account_label || a.connection_id}
        </option>
      ))}
    </select>
  )
}

function StringList({ value, onChange, a11y }) {
  const items = Array.isArray(value) && value.length ? value : ['', '']
  const set = (i, v) => onChange(items.map((x, j) => (j === i ? v : x)))
  return (
    <div className="space-y-2" id={a11y.id}>
      {items.map((item, i) => (
        <div key={i} className="flex gap-2">
          <input className={CONTROL} aria-label={`Option ${i + 1}`} value={item} onChange={(e) => set(i, e.target.value)} />
          {items.length > 2 && (
            <button
              type="button"
              className="cursor-pointer text-sm text-ink-muted hover:text-error"
              onClick={() => onChange(items.filter((_, j) => j !== i))}
            >
              Remove
            </button>
          )}
        </div>
      ))}
      <button type="button" className="cursor-pointer text-sm font-semibold text-accent hover:underline" onClick={() => onChange([...items, ''])}>
        + Add an option
      </button>
    </div>
  )
}

export default function ConfigField({ field, value, error, onChange, results, connectionId, app, appLabel, operators }) {
  const label = field.required || field.kind === 'connection' ? field.label : `${field.label} (optional)`

  const control = (a11y) => {
    switch (field.kind) {
      case 'text':
      case 'long_text':
        if (field.accepts_chips) {
          return (
            <ChipTextInput
              value={value}
              onChange={onChange}
              results={results}
              multiline={field.kind === 'long_text'}
              placeholder={field.placeholder}
              a11y={a11y}
            />
          )
        }
        return field.kind === 'long_text' ? (
          <textarea {...a11y} rows={4} placeholder={field.placeholder ?? ''} value={value ?? ''} onChange={(e) => onChange(e.target.value)} />
        ) : (
          <input {...a11y} placeholder={field.placeholder ?? ''} value={value ?? ''} onChange={(e) => onChange(e.target.value)} />
        )
      case 'number':
        return (
          <input
            {...a11y}
            type="number"
            inputMode="numeric"
            min={field.min ?? undefined}
            max={field.max ?? undefined}
            value={value ?? ''}
            onChange={(e) => onChange(e.target.value === '' ? null : Number(e.target.value))}
          />
        )
      case 'toggle':
        return <Toggle checked={Boolean(value)} onChange={onChange} a11y={a11y} />
      case 'select':
        return (
          <select {...a11y} value={value ?? ''} onChange={(e) => onChange(e.target.value)}>
            <option value="" disabled>
              Choose one
            </option>
            {field.options.map((o) => (
              <option key={o.value} value={o.value}>
                {o.label}
              </option>
            ))}
          </select>
        )
      case 'multi_select': {
        const chosen = Array.isArray(value) ? value : []
        return (
          <fieldset id={a11y.id} aria-describedby={a11y['aria-describedby']} className="flex flex-wrap gap-3">
            {field.options.map((o) => (
              <label key={o.value} className="flex cursor-pointer items-center gap-1.5 text-sm">
                <input
                  type="checkbox"
                  className="accent-accent"
                  checked={chosen.includes(o.value)}
                  onChange={(e) => onChange(e.target.checked ? [...chosen, o.value] : chosen.filter((v) => v !== o.value))}
                />
                {o.label}
              </label>
            ))}
          </fieldset>
        )
      }
      case 'remote_select':
        return (
          <RemoteSelect
            source={field.options_source}
            connectionId={connectionId}
            value={value}
            onChange={onChange}
            a11y={a11y}
            loadingText={field.loading_text}
            fallbackText={field.fallback_text}
          />
        )
      case 'connection':
        return <ConnectionPicker app={app} value={value} onChange={onChange} appLabel={appLabel} a11y={a11y} />
      case 'time':
        return <input {...a11y} type="time" value={value ?? ''} onChange={(e) => onChange(e.target.value)} />
      case 'date_time':
        return <input {...a11y} type="datetime-local" value={value ?? ''} onChange={(e) => onChange(e.target.value)} />
      case 'rules':
        return <RulesField value={value} onChange={onChange} results={results} operators={operators} max={field.max} a11y={a11y} />
      case 'string_list':
        return <StringList value={value} onChange={onChange} a11y={a11y} />
      default:
        return <p className="text-sm text-ink-muted">This setting can't be shown yet.</p>
    }
  }

  return (
    <Field label={label} hint={field.kind === 'connection' ? undefined : field.help} error={error}>
      {control}
    </Field>
  )
}