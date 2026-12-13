// Shows what went into or came out of a step as a plain list of labels and
// values, never as code. Long lists are summarised.
import { keyWords } from '@/lib/runWords'

function Value({ value, depth }) {
  if (value === null || value === undefined || value === '') return <span className="text-ink-muted">empty</span>
  if (typeof value === 'boolean') return <span>{value ? 'Yes' : 'No'}</span>
  if (typeof value === 'number' || typeof value === 'string') return <span className="whitespace-pre-wrap break-words">{String(value)}</span>
  if (Array.isArray(value)) {
    if (value.length === 0) return <span className="text-ink-muted">none</span>
    // Text pieces from a message with results inserted: show the joined text.
    if (value.every((p) => p && typeof p === 'object' && ('text' in p || 'chip' in p))) {
      return <span>{value.map((p) => p.text ?? '[result]').join('')}</span>
    }
    return <span>{value.length === 1 ? '1 item' : `${value.length} items`}</span>
  }
  if (typeof value === 'object') {
    if (depth >= 1) return <span>{Object.keys(value).length} details</span>
    return <ValueList data={value} depth={depth + 1} />
  }
  return <span>{String(value)}</span>
}

export default function ValueList({ data, depth = 0 }) {
  if (data === null || data === undefined) return <p className="text-sm text-ink-muted">Nothing recorded.</p>
  if (typeof data !== 'object' || Array.isArray(data)) return <Value value={data} depth={depth} />
  const entries = Object.entries(data)
  if (entries.length === 0) return <p className="text-sm text-ink-muted">Nothing recorded.</p>
  return (
    <dl className="grid grid-cols-[minmax(6rem,auto)_1fr] gap-x-4 gap-y-1 text-sm">
      {entries.map(([k, v]) => (
        <div key={k} className="contents">
          <dt className="text-ink-muted">{keyWords(k)}</dt>
          <dd className="text-ink">
            <Value value={v} depth={depth} />
          </dd>
        </div>
      ))}
    </dl>
  )
}