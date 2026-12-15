// The editor's bottom row, "Status": tells people what to do next.
//   1. The status strip: Draft -> Configured -> Valid -> Ran (in the row's header).
//   2. The guide bar: ONE "Next step" sentence that names the step, with a
//      Show me button that jumps to it and makes it glow. When nothing is left,
//      "All set. Press Run to try it."
//   3. Everything to sort out, grouped by step (To do / Fix / Note). Click a
//      line to jump to its step.
//   4. The latest run: each step's result, then a link to its full details.
import { Link } from 'react-router-dom'
import { ArrowRight, Check, ChevronRight, Lightbulb } from 'lucide-react'
import { StatusLabel } from '@/components/ui'
import AppIcon from '@/components/common/AppIcon'
import { LEVEL_TONE, LEVEL_WORDS, nextStep, stepsNeedingWork } from '@/lib/problems'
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
    <span className="flex items-center gap-1 text-xs" aria-label="Workflow status">
      {STAGES.map(([key, word], i) => (
        <span key={key} className="flex items-center gap-1">
          {i > 0 && <ChevronRight size={12} aria-hidden="true" className="text-ink-muted" />}
          <span
            className={`flex items-center gap-1 rounded-full px-2 py-0.5 ${
              i === reached ? 'bg-ink font-semibold text-paper' : i < reached ? 'font-medium text-ink' : 'text-ink-muted'
            }`}
            aria-current={i === reached ? 'step' : undefined}
          >
            {i < reached && <Check size={12} aria-hidden="true" />}
            {word}
          </span>
        </span>
      ))}
    </span>
  )
}

// A step's name as people see it on the canvas.
function useLabelOf() {
  const definitionFor = useWorkflowStore((s) => s.definitionFor)
  return (node) => definitionFor(node)?.label ?? 'This step'
}

const Name = ({ children }) => <strong className="font-semibold text-ink">“{children}”</strong>

// The guide bar.
function NextStep() {
  const validation = useWorkflowStore((s) => s.validation)
  const nodes = useWorkflowStore((s) => s.nodes)
  const edges = useWorkflowStore((s) => s.edges)
  const showMe = useWorkflowStore((s) => s.showMe)
  const labelOf = useLabelOf()

  if (!validation) return <p className="text-sm text-ink-muted">Checking your workflow…</p>

  const step = nextStep(validation, nodes, edges, labelOf)
  if (!step)
    return (
      <p className="flex items-center gap-2 rounded-lg border border-success/30 bg-success-tint px-3 py-2 text-sm font-medium text-success">
        <Check size={16} aria-hidden="true" />
        All set. Press Run to try it.
      </p>
    )

  let sentence
  if (step.kind === 'connect' && step.fromLabel)
    sentence = (
      <>
        Connect <Name>{step.label}</Name> to <Name>{step.fromLabel}</Name>: drag from the right dot of <Name>{step.fromLabel}</Name> to the left dot of <Name>{step.label}</Name>.
      </>
    )
  else sentence = step.message

  const left = stepsNeedingWork(validation)
  return (
    <div className="flex flex-wrap items-center gap-3 rounded-lg border border-accent/20 bg-mist px-3 py-2">
      <Lightbulb size={16} aria-hidden="true" className="shrink-0 text-accent" />
      <p className="min-w-0 flex-1 text-sm text-ink">
        <span className="font-semibold">Next step: </span>
        {sentence}
        {left > 1 && <span className="text-ink-muted"> ({left} steps still need something.)</span>}
      </p>
      {step.nodeId && (
        <button
          type="button"
          onClick={() => showMe(step.nodeId)}
          className="flex items-center gap-1 rounded-full bg-accent px-3 py-1 text-sm font-medium text-paper hover:opacity-90 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
        >
          Show me <ArrowRight size={14} aria-hidden="true" />
        </button>
      )}
    </div>
  )
}

const LEVEL_ORDER = { error: 0, todo: 1, warning: 2 }

function Problems() {
  const validation = useWorkflowStore((s) => s.validation)
  const nodes = useWorkflowStore((s) => s.nodes)
  const definitionFor = useWorkflowStore((s) => s.definitionFor)
  const showMe = useWorkflowStore((s) => s.showMe)
  if (!validation) return null
  if (validation.problems.length === 0) return <p className="text-sm text-ink-muted">Nothing to sort out.</p>

  // Problems for the same step sit together; ones about the whole workflow come first.
  const groups = new Map()
  for (const p of validation.problems) {
    const key = p.node_id ?? ''
    if (!groups.has(key)) groups.set(key, [])
    groups.get(key).push(p)
  }
  const ordered = [...groups.entries()].sort(([a], [b]) => (a === '' ? -1 : b === '' ? 1 : 0))

  return (
    <div className="space-y-3">
      {ordered.map(([nodeId, problems]) => {
        const node = nodes.find((n) => n.id === nodeId)
        const definition = node ? definitionFor(node) : null
        const jump = () => node && showMe(nodeId)
        const sorted = [...problems].sort((a, b) => (LEVEL_ORDER[a.level] ?? 3) - (LEVEL_ORDER[b.level] ?? 3))
        return (
          <section key={nodeId || 'workflow'}>
            <button
              type="button"
              disabled={!node}
              onClick={jump}
              title={node ? 'Show this step on the canvas' : undefined}
              className="mb-1 flex items-center gap-2 rounded-md px-1 text-sm font-semibold text-ink enabled:cursor-pointer enabled:hover:text-accent focus-visible:outline-2 focus-visible:outline-accent"
            >
              {definition ? (
                <AppIcon provider={node.data.provider} typeId={definition.type_id} group={definition.group} size={13} />
              ) : (
                <AppIcon size={13} />
              )}
              {definition?.label ?? 'Whole workflow'}
            </button>
            <ul className="space-y-0.5 pl-8">
              {sorted.map((p, i) => (
                <li key={i}>
                  <button
                    type="button"
                    disabled={!node}
                    onClick={jump}
                    className="flex w-full items-start gap-2 rounded-md px-2 py-1 text-left text-sm hover:bg-mist focus-visible:outline-2 focus-visible:outline-accent disabled:hover:bg-transparent"
                  >
                    <StatusLabel tone={LEVEL_TONE[p.level] ?? 'neutral'}>{LEVEL_WORDS[p.level] ?? 'Note'}</StatusLabel>
                    <span className="text-ink">{p.message}</span>
                  </button>
                </li>
              ))}
            </ul>
          </section>
        )
      })}
    </div>
  )
}

function StepIcon({ nodeId }) {
  const node = useWorkflowStore((s) => s.nodes.find((n) => n.id === nodeId))
  const definition = useWorkflowStore((s) => (node ? s.definitionFor(node) : null))
  if (!definition) return null
  return <AppIcon provider={node.data.provider} typeId={definition.type_id} group={definition.group} size={12} />
}

function RunProgress() {
  const run = useWorkflowStore((s) => s.run)
  const nodes = useWorkflowStore((s) => s.nodes)
  const definitionFor = useWorkflowStore((s) => s.definitionFor)
  const focusNode = useWorkflowStore((s) => s.focusNode)
  if (!run) return <p className="text-sm text-ink-muted">You haven't run this yet. When it's ready, press Run to try it.</p>
  const labelOf = (id) => {
    const node = nodes.find((n) => n.id === id)
    return node ? definitionFor(node)?.label ?? id : id
  }
  return (
    <div className="space-y-2">
      <div className="flex items-center gap-2 text-sm">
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
              <StepIcon nodeId={r.node_id} />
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
      <NextStep />
      <div className="grid gap-4 md:grid-cols-2">
        <section aria-label="Everything to sort out">
          <h3 className="mb-1 font-mono text-xs uppercase tracking-wide text-ink-muted">Everything to sort out</h3>
          <Problems />
        </section>
        <section aria-label="Latest run">
          <h3 className="mb-1 font-mono text-xs uppercase tracking-wide text-ink-muted">Latest run</h3>
          <RunProgress />
        </section>
      </div>
    </div>
  )
}