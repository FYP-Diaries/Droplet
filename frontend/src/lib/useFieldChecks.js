// Field checks that run when the user leaves a field (on blur), not while they
// type and not only on submit. Once a field has been flagged, it is checked
// again on every change, so the message clears the moment it is fixed.
//
//   const f = useFieldChecks({ email: '' }, { email: (v, all) => emailProblem(v) })
//   <input value={f.values.email} onChange={f.change('email')} onBlur={f.blur('email')} />
//   f.errors.email          the message to show, or ''
//   f.checkAll()            checks everything; returns the first bad field's name, or null
import { useState } from 'react'

export default function useFieldChecks(initial, checks) {
  const [values, setValues] = useState(initial)
  const [shown, setShown] = useState({}) // fields whose message is visible

  const messageFor = (key, all) => (checks[key] ? checks[key](all[key] ?? '', all) || '' : '')

  const errors = Object.fromEntries(Object.keys(checks).map((k) => [k, shown[k] ? messageFor(k, values) : '']))

  const change = (key) => (e) => {
    const value = e?.target ? e.target.value : e
    setValues((v) => ({ ...v, [key]: value }))
  }
  const blur = (key) => () => {
    if (messageFor(key, values)) setShown((s) => ({ ...s, [key]: true }))
  }
  const set = (key, value) => setValues((v) => ({ ...v, [key]: value }))

  function checkAll() {
    const bad = Object.keys(checks).filter((k) => messageFor(k, values))
    setShown((s) => ({ ...s, ...Object.fromEntries(bad.map((k) => [k, true])) }))
    return bad[0] ?? null
  }

  return { values, errors, change, blur, set, checkAll }
}