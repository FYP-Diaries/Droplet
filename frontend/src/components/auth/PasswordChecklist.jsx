// The password rules as a small task list under the field. Each rule is red with
// an ✗ until it is met, then turns green with a ✓ as the user types.
import { Check, X } from 'lucide-react'
import { PASSWORD_RULES } from '@/lib/authErrors'

export default function PasswordChecklist({ value, id }) {
  return (
    <ul id={id} className="grid gap-1 pt-1 text-xs sm:grid-cols-2" aria-label="Password rules">
      {PASSWORD_RULES.map((rule) => {
        const met = rule.test(value ?? '')
        return (
          <li key={rule.id} className={`flex items-center gap-1.5 transition-colors ${met ? 'text-success' : 'text-error'}`}>
            {met ? <Check size={14} strokeWidth={2.5} aria-hidden="true" /> : <X size={14} strokeWidth={2.5} aria-hidden="true" />}
            <span>{rule.label}</span>
            <span className="sr-only">{met ? 'done' : 'not yet'}</span>
          </li>
        )
      })}
    </ul>
  )
}