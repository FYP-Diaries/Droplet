// The editor's bottom row, "Status" (UI direction v1): step-by-step feedback.
//   1. The status strip: Draft -> Configured -> Valid -> Ran (in the row's header).
//   2. The problems list from the last check. Click one to jump to its step.
//   3. While a run is going, each step's result as it finishes, then a link
//      to the run's full details in Run history (/runs/:logId).
import { Link } from 'react-router-dom'
import { StatusLabel } from '@/components/ui'
import { stageOf, useWorkflowStore } from '@/store/workflowStore'

const RUN_DONE = ['success', 'failed', 'cancelled', 'timed_out']

const STAGES = [
  ['draft', 'Draft'],
  ['configured', 'Configured'],
  ['valid', 'Valid'],
  ['ran', 'Ran'],
]

// Shown in the Status header, so it stays visible when the row is collapsed.
export function Strip() {
  const stage = useWorkflowStore(stageOf)
  const reached = STAGES.findIndex(([key]) => key === stage)
  return (
    <span className="flex items-center gap-2 font-mono text-xs uppercase tracking-wide" aria-label="Workflow status">
      {STAGES.map(([key, word], i) => (
        <span key={key} className="flex items-center gap-2">
          {i > 0 && <span className="text-line" aria-hidden="true">→</span>}
          <span
            className={i === reached ? 'rounded-sm bg-ink px-2 py-0.5 text-paper' : i < reached ? 'text-ink' : 'text-ink-muted'}
            aria-current={i === reached ? 'step' : undefined}
          >
            {word}
          </span>
        </span>
      ))}
    </span>
  )
}

function Problems() {
  const validation = useWorkflowStore((s) => s.validation)
  const checking = useWorkflowStore((s) => s.checking)
  const focusNode = useWorkflowStore((s) => s.focusNode)
  if (!validation) return <p className="text-sm text-ink-muted">{checking ? 'Checking…' : 'Not checked yet.'}</p>
  if (validation.problems.length === 0)
    return <p className="text-sm text-success">No problems found. This automation is ready to run.</p>
  return (
    <ul className="space-y-1">
      {validation.problems.map((p, i) => (
        <li key={i}>
          <button
            type="button"
            disabled={!p.node_id}
            onClick={() => p.node_id && focusNode(p.node_id)}
            className="flex w-full items-start gap-2 rounded-sm px-2 py-1 text-left text-sm hover:bg-mist focus-visible:outline-2 focus-visible:outline-accent disabled:hover:bg-transparent"
          >
            <StatusLabel tone={p.level === 'error' ? 'error' : 'warning'}>{p.level === 'error' ? 'Fix' : 'Note'}</StatusLabel>
            <span className="text-ink">{p.message}</span>
          </button>
        </li>
      ))}
    </ul>
  )
}

function RunProgress() {
  const run = useWorkflowStore((s) => s.run)
  const nodes = useWorkflowStore((s) => s.nodes)
  const definitionFor = useWorkflowStore((s) => s.definitionFor)
  const focusNode = useWorkflowStore((s) => s.focusNode)
  if (!run) return <p className="text-sm text-ink-muted">Press Run to try this automation.</p>
  const labelOf = (id) => {
    const node = nodes.find((n) => n.id === id)
    return node ? definitionFor(node)?.label ?? id : id
  }
  return (
    <div className="space-y-2">
      <div className="flex items-center gap-2 text-sm">
        <span className="text-ink">Latest run</span>
        <StatusLabel status={run.status} />
        {run.duration_ms != null && <span className="font-mono text-xs text-ink-muted">{(run.duration_ms / 1000).toFixed(1)} s</span>}
        {RUN_DONE.includes(run.status) && (
          <Link to={`/runs/${run.log_id}`} className="ml-auto text-accent hover:underline">See full details</Link>
        )}
      </div>
      {run.error_summary && <p className="text-sm text-error">{run.error_summary}</p>}
      <ol className="space-y-1">
        {(run.node_results ?? []).map((r) => (
          <li key={r.node_id}>
            <button type="button" onClick={() => focusNode(r.node_id)} className="flex items-center gap-2 rounded-sm px-2 py-0.5 text-sm hover:bg-mist">
              <StatusLabel status={r.status} />
              <span className="text-ink">{labelOf(r.node_id)}</span>
              {r.message && r.status !== 'success' && <span className="text-ink-muted">· {r.message}</span>}
            </button>
          </li>
        ))}
      </ol>
    </div>
  )
}

export default function StatusRow() {
  const message = useWorkflowStore((s) => s.message)
  const dismiss = useWorkflowStore((s) => s.dismissMessage)
  return (
    <div className="space-y-3 p-4">
      {message && (
        <p role="alert" className="flex items-center justify-between rounded-md border border-error/30 bg-error-tint px-3 py-2 text-sm text-error">
          {message}
          <button type="button" onClick={dismiss} className="font-mono text-xs underline">Dismiss</button>
        </p>
      )}
      <div className="grid gap-4 md:grid-cols-2">
        <section aria-label="Problems">
          <h3 className="mb-1 font-mono text-xs uppercase tracking-wide text-ink-muted">Problems</h3>
          <Problems />
        </section>
        <section aria-label="Run">
          <h3 className="mb-1 font-mono text-xs uppercase tracking-wide text-ink-muted">Run</h3>
          <RunProgress />
        </section>
      </div>
    </div>
  )
}