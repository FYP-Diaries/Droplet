// The If / Else rules: "<a result> <compares how> <value>", up to 5 rules.
// Each rule is stored as
//   { value_type, left: [chip piece], operator, right: [{ text }] }
// value_type (text, number or yes/no) comes from the chosen result, and decides
// which comparisons are offered.
const CONTROL = 'hold w-full bg-card px-2 py-1.5 text-sm text-ink'

const TYPE_FOR_OUTPUT = { number: 'number', yes_no: 'yes_no' } // everything else compares as text

function blankRule() {
  return { value_type: 'text', left: [], operator: '', right: [] }
}

function chosenIndex(rule, results) {
  const chip = rule.left?.[0]?.chip
  if (!chip) return ''
  const i = results.findIndex((r) => r.nodeId === chip.node_id && r.key === chip.output)
  return i === -1 ? 'missing' : String(i)
}

export default function RulesField({ value, onChange, results, operators, max = 5, a11y }) {
  const rules = Array.isArray(value) && value.length ? value : [blankRule()]
  const update = (i, patch) => onChange(rules.map((r, j) => (j === i ? { ...r, ...patch } : r)))

  if (results.length === 0) {
    return (
      <p id={a11y.id} className="text-sm text-ink-muted">
        Wire an earlier step into this one first. Its results are what the rules check.
      </p>
    )
  }

  return (
    <div id={a11y.id} aria-describedby={a11y['aria-describedby']} className="space-y-3">
      {rules.map((rule, i) => {
        const ops = operators?.[rule.value_type] ?? []
        const needsValue = rule.operator && !operators?.without_value?.includes(rule.operator)
        const right = rule.right?.map((p) => p.text ?? '').join('') ?? ''
        return (
          <div key={i} className="space-y-2 rounded-md border border-line bg-paper p-3">
            <div className="flex items-center justify-between">
              <span className="font-mono text-xs uppercase tracking-wide text-ink-muted">Rule {i + 1}</span>
              {rules.length > 1 && (
                <button
                  type="button"
                  className="cursor-pointer text-xs text-ink-muted hover:text-error"
                  onClick={() => onChange(rules.filter((_, j) => j !== i))}
                >
                  Remove
                </button>
              )}
            </div>
            <select
              aria-label={`Rule ${i + 1}: what to check`}
              className={CONTROL}
              value={chosenIndex(rule, results)}
              onChange={(e) => {
                const r = results[Number(e.target.value)]
                update(i, {
                  left: [{ chip: { node_id: r.nodeId, output: r.key } }],
                  value_type: TYPE_FOR_OUTPUT[r.type] ?? 'text',
                  operator: '',
                })
              }}
            >
              <option value="" disabled>Choose a result to check</option>
              {chosenIndex(rule, results) === 'missing' && <option value="missing" disabled>A result that is no longer available</option>}
              {results.map((r, k) => (
                <option key={`${r.nodeId}.${r.key}`} value={k}>{r.stepLabel} · {r.label}</option>
              ))}
            </select>
            <select
              aria-label={`Rule ${i + 1}: how to compare`}
              className={CONTROL}
              value={rule.operator ?? ''}
              onChange={(e) => update(i, { operator: e.target.value })}
            >
              <option value="" disabled>Choose how to compare</option>
              {ops.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
            </select>
            {needsValue && (
              <input
                aria-label={`Rule ${i + 1}: value to compare with`}
                className={CONTROL}
                inputMode={rule.value_type === 'number' ? 'decimal' : undefined}
                placeholder={rule.value_type === 'number' ? 'A number' : 'Some text'}
                value={right}
                onChange={(e) => update(i, { right: e.target.value ? [{ text: e.target.value }] : [] })}
              />
            )}
          </div>
        )
      })}
      {rules.length < max && (
        <button type="button" className="cursor-pointer text-sm font-semibold text-accent hover:underline" onClick={() => onChange([...rules, blankRule()])}>
          + Add a rule
        </button>
      )}
    </div>
  )
}