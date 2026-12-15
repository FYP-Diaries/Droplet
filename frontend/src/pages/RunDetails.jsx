// One run, step by step (Module IX).
//   * The header says how the run went, when, how long it took, and its run ID.
//   * A failed run opens with the plain reason from the error catalogue and what to do.
//   * Each step shows its own result, how many tries it took, and on request what
//     went in and what came out, as plain labels and values.
//   * While the run is still going, the page refreshes itself every second.
// Each step shows its app's logo (or the step's icon), and a failed step gets a
// red edge so it stands out (UI direction v2, Fayzan item 6).
// Step names come from graph_snapshot (the exact version the run used), so
// renaming or deleting a step later doesn't change the history.
import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import AppIcon from '@/components/common/AppIcon'
import DropletMark from '@/components/brand/DropletMark'
import { Notice, StatusLabel } from '@/components/ui'
import ValueList from '@/components/runs/ValueList'
import { KINDS, typeIdFor } from '@/lib/nodeKinds'
import { durationWords, stateWords, triggerWords, whenWords } from '@/lib/runWords'
import { getNodeTypes } from '@/services/nodeTypeService'
import { RUN_FINISHED, getErrorCatalogue, getRunDetails } from '@/services/runService'

const POLL_MS = 1000

function orderedResults(run) {
  const raw = run.node_results ?? []
  const list = Array.isArray(raw) ? raw : Object.values(raw)
  const order = (run.graph_snapshot?.nodes ?? []).map((n) => n.node_id)
  const byId = Object.fromEntries(list.map((r) => [r.node_id, r]))
  // Steps that ran, in run order; steps that never ran are listed after them.
  const ran = list.map((r) => r.node_id)
  const notRun = order.filter((id) => !byId[id])
  return [...ran.map((id) => byId[id]), ...notRun.map((id) => ({ node_id: id, status: 'not_run' }))]
}

function Step({ result, node, definition, catalogue, index }) {
  const [open, setOpen] = useState(result.status === 'failed')
  const kind = KINDS[node?.node_type] ?? KINDS.action
  const info = result.error_category ? catalogue[result.error_category] : null
  const hasData = result.input != null || result.output != null
  const failed = result.status === 'failed' || result.status === 'timed_out'
  return (
    <li className={`hold border-l-[6px] ${failed ? 'border-l-error' : kind.stripe} bg-card ${result.status === 'not_run' ? 'opacity-70' : ''}`}>
      <div className="flex flex-wrap items-center gap-3 px-4 py-3">
        <span className="font-mono text-xs text-ink-muted">{index + 1}</span>
        <AppIcon provider={node?.provider} typeId={node ? typeIdFor(node) : undefined} size={18} />
        <div className="min-w-0 flex-1">
          <p className="text-xs text-ink-muted">
            {node?.provider ? <span className="font-semibold text-ink">{definition?.group ?? node.provider}</span> : kind.word}
            {node?.provider ? ` · ${kind.word}` : ''}
          </p>
          <p className="font-semibold text-ink">{definition?.label ?? 'A step that no longer exists'}</p>
        </div>
        {result.status === 'not_run' ? (
          <StatusLabel tone="neutral">Didn't run</StatusLabel>
        ) : (
          <StatusLabel status={result.status}>{stateWords(result.status)}</StatusLabel>
        )}
        {result.duration_ms != null && result.status !== 'not_run' && (
          <span className="font-mono text-xs text-ink-muted">{durationWords(result.duration_ms)}</span>
        )}
        {result.attempts > 1 && <span className="font-mono text-xs text-ink-muted">{result.attempts} tries</span>}
      </div>

      {result.status === 'failed' && (
        <div className="mx-4 mb-3 space-y-1 rounded-md border border-error/30 bg-error-tint px-3 py-2 text-sm text-error">
          {info && <p className="font-semibold">{info.title}</p>}
          {result.message && <p>{result.message}</p>}
          {info && <p className="text-ink">{info.what_to_do}</p>}
        </div>
      )}
      {result.status !== 'failed' && result.message && <p className="mx-4 mb-3 text-sm text-ink-muted">{result.message}</p>}

      {hasData && (
        <div className="border-t border-line px-4 py-2">
          <button
            type="button"
            aria-expanded={open}
            onClick={() => setOpen(!open)}
            className="cursor-pointer text-sm font-semibold text-accent hover:underline"
          >
            {open ? 'Hide what went in and out' : 'Show what went in and out'}
          </button>
          {open && (
            <div className="grid gap-4 py-3 md:grid-cols-2">
              <div className="space-y-1">
                <p className="font-mono text-xs uppercase tracking-wide text-ink-muted">Went in</p>
                <ValueList data={result.input} />
              </div>
              <div className="space-y-1">
                <p className="font-mono text-xs uppercase tracking-wide text-ink-muted">Came out</p>
                <ValueList data={result.output} />
              </div>
            </div>
          )}
        </div>
      )}
    </li>
  )
}

export default function RunDetails() {
  const { logId } = useParams()
  const [run, setRun] = useState(null)
  const [error, setError] = useState('')
  const [definitions, setDefinitions] = useState({})
  const [catalogue, setCatalogue] = useState({})

  useEffect(() => {
    getNodeTypes()
      .then((d) => setDefinitions(Object.fromEntries(d.node_types.map((t) => [t.type_id, t]))))
      .catch(() => setDefinitions({}))
    getErrorCatalogue().then(setCatalogue)
  }, [])

  // Load the run; keep refreshing while it is queued or running.
  useEffect(() => {
    let live = true
    let timer = null
    const load = () =>
      getRunDetails(logId)
        .then((data) => {
          if (!live) return
          setRun(data)
          setError('')
          if (!RUN_FINISHED.includes(data.status)) timer = setTimeout(load, POLL_MS)
        })
        .catch((err) => live && setError(err.message))
    load()
    return () => {
      live = false
      clearTimeout(timer)
    }
  }, [logId])

  if (error && !run) {
    return (
      <div className="mx-auto max-w-4xl space-y-4 p-8">
        <Link to="/runs" className="text-sm font-semibold text-accent hover:underline">← All runs</Link>
        <Notice tone="error">{error}</Notice>
      </div>
    )
  }
  if (!run) return <p className="p-8 text-ink-muted" role="status">Loading this run…</p>

  const nodesById = Object.fromEntries((run.graph_snapshot?.nodes ?? []).map((n) => [n.node_id, n]))
  const results = orderedResults(run)
  const runInfo = run.error_category ? catalogue[run.error_category] : null
  const going = !RUN_FINISHED.includes(run.status)
  const doneCount = results.filter((r) => r.status === 'success').length

  return (
    <div className="mx-auto max-w-4xl space-y-6 p-8">
      <Link to="/runs" className="text-sm font-semibold text-accent hover:underline">← All runs</Link>

      <header className="space-y-3">
        <div className="flex flex-wrap items-center gap-3">
          <h1 className="font-heading text-2xl">{run.workflow_title || 'Untitled workflow'}</h1>
          <StatusLabel status={run.status}>{stateWords(run.status)}</StatusLabel>
          {going && <span className="font-mono text-xs text-ink-muted" role="status">Updating…</span>}
        </div>
        <dl className="flex flex-wrap gap-x-8 gap-y-1 text-sm">
          <div><dt className="inline text-ink-muted">Started: </dt><dd className="inline">{whenWords(run.started_at ?? run.queued_at)}</dd></div>
          <div><dt className="inline text-ink-muted">Took: </dt><dd className="inline">{durationWords(run.duration_ms)}</dd></div>
          <div><dt className="inline text-ink-muted">How: </dt><dd className="inline">{triggerWords(run.trigger_type)}</dd></div>
          <div><dt className="inline text-ink-muted">Run ID: </dt><dd className="inline font-mono text-xs">{run.log_id}</dd></div>
        </dl>
        {run.workflow_id && (
          <Link to={`/workflows/${run.workflow_id}`} className="inline-block text-sm font-semibold text-accent hover:underline">
            Open this workflow
          </Link>
        )}
      </header>

      {run.status === 'success' && (
        <div className="fade-in flex items-center gap-4 rounded-md border border-success/30 bg-success-tint px-4 py-3" role="status">
          <DropletMark size={32} />
          <div>
            <p className="font-semibold text-ink">Your drop landed</p>
            <p className="text-sm text-ink-muted">
              {doneCount === 1 ? 'The step finished' : `All ${doneCount} steps finished`}
              {run.duration_ms != null ? ` in ${durationWords(run.duration_ms)}` : ''}. Open a step below to see what it did.
            </p>
          </div>
        </div>
      )}
      {run.status === 'failed' && (
        <div className="space-y-2 rounded-md border border-error/30 bg-error-tint px-4 py-3" role="alert">
          <p className="text-xs font-semibold tracking-wide text-error uppercase">Here's what went wrong and how to fix it</p>
          <p className="font-semibold text-error">{runInfo?.title ?? 'This run stopped at a step'}</p>
          {run.error_summary && <p className="text-sm text-error">{run.error_summary}</p>}
          {runInfo && <p className="text-sm text-ink"><span className="font-semibold">How to fix it: </span>{runInfo.what_to_do}</p>}
        </div>
      )}
      {run.status === 'timed_out' && (
        <Notice tone="error">
          Here's what went wrong: this run took longer than 3 minutes, so Droplet stopped it. Try again, or split the work into smaller workflows.
        </Notice>
      )}

      <section className="space-y-3">
        <h2 className="text-sm font-semibold text-ink">Steps</h2>
        {results.length === 0 ? (
          <p className="text-sm text-ink-muted">{going ? 'The run is about to start.' : 'No steps were recorded for this run.'}</p>
        ) : (
          <ol className="space-y-3">
            {results.map((r, i) => {
              const node = nodesById[r.node_id]
              const definition = node ? definitions[typeIdFor(node)] : null
              return <Step key={r.node_id} index={i} result={r} node={node} definition={definition} catalogue={catalogue} />
            })}
          </ol>
        )}
      </section>
    </div>
  )
}