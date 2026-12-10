// Small building blocks shared by the auth screens (and later the form drawer).
import { useId } from 'react'

export function Button({ children, loading = false, variant = 'primary', className = '', ...props }) {
  const styles = {
    primary: 'bg-sky-600 text-white hover:bg-sky-700 disabled:bg-sky-300',
    ghost: 'text-sky-700 hover:underline disabled:text-slate-400',
  }
  return (
    <button
      className={`rounded-md px-4 py-2 text-sm font-medium transition ${styles[variant]} ${className}`}
      disabled={loading || props.disabled}
      {...props}
    >
      {loading ? 'Please wait…' : children}
    </button>
  )
}

export function TextField({ label, error, hint, ...props }) {
  const id = useId()
  return (
    <div className="space-y-1">
      <label htmlFor={id} className="block text-sm font-medium text-slate-700">
        {label}
      </label>
      <input
        id={id}
        aria-invalid={Boolean(error)}
        aria-describedby={error || hint ? `${id}-msg` : undefined}
        className={`w-full rounded-md border px-3 py-2 text-sm outline-none focus:ring-2 ${
          error ? 'border-red-400 focus:ring-red-200' : 'border-slate-300 focus:ring-sky-200'
        }`}
        {...props}
      />
      {(error || hint) && (
        <p id={`${id}-msg`} className={`text-xs ${error ? 'text-red-600' : 'text-slate-500'}`}>
          {error || hint}
        </p>
      )}
    </div>
  )
}

export function Notice({ tone = 'info', children }) {
  const styles = {
    info: 'border-sky-200 bg-sky-50 text-sky-900',
    error: 'border-red-200 bg-red-50 text-red-800',
    success: 'border-emerald-200 bg-emerald-50 text-emerald-900',
  }
  return (
    <div role={tone === 'error' ? 'alert' : 'status'} className={`rounded-md border px-3 py-2 text-sm ${styles[tone]}`}>
      {children}
    </div>
  )
}