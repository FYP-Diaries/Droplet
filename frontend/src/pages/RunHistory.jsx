// Run history (Module IX): every run of the user's workflows, newest first.
// Each row says, in words, which workflow ran, how it went, when, how it
// started and how long it took. A failed run shows its plain reason.
// Click a row for the step-by-step details.
// Each row starts with a coloured edge for how it went (green success, red
// failure, amber stopped, teal still going), next to the words, never instead
// of them (UI direction v2, Fayzan item 6).
import { useCallback, useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { Button, Notice, StatusLabel } from '@/components/ui'
import { durationWords, stateWords, triggerWords, whenWords } from '@/lib/runWords'
import { RUN_FINISHED, getErrorCatalogue, listRuns } from '@/services/runService'

const REFRESH_MS = 3000 // while any run is still going

const EDGE = {
  success: 'shadow-[inset_4px_0_0_var(--success)]',
  failed: 'shadow-[inset_4px_0_0_var(--error)]',
  timed_out: 'shadow-[inset_4px_0_0_var(--error)]',
  cancelled: 'shadow-[inset_4px_0_0_var(--warning)]',
  queued: 'shadow-[inset_4px_0_0_var(--accent)]',
  running: 'shadow-[inset_4px_0_0_var(--accent)]',
}

export default function RunHistory() {
  const navigate = useNavigate()
  const [state, setState] = useState({ status: 'loading', runs: [], message: '' })
  const [catalogue, setCatalogue] = useState({})

  const load = useCallback(() => {
    return listRuns()
      .then((runs) => setState({ status: 'ready', runs, message: '' }))
      .catch((err) => setState((s) => ({ status: s.runs.length ? 'ready' : 'error', runs: s.runs, message: err.message })))
  }, [])

  useEffect(() => {
    load()
    getErrorCatalogue().then(setCatalogue)
  }, [load])

  // Keep the list fresh while something is queued or running.
  const anyGoing = state.runs.some((r) => !RUN_FINISHED.includes(r.status))
  useEffect(() => {
    if (!anyGoing) return
    const t = setInterval(load, REFRESH_MS)
    return () => clearInterval(t)
  }, [anyGoing, load])

  return (
    <div className="mx-auto max-w-5xl space-y-6 p-8">
      <div className="flex items-end justify-between">
        <div>
          <h1 className="font-heading text-2xl">Run history</h1>
          <p className="text-sm text-ink-muted">Your latest 100 runs. Droplet keeps the last 50 runs of each workflow.</p>
        </div>
        <Button variant="secondary" onClick={() => { setState((s) => ({ ...s, status: s.runs.length ? 'ready' : 'loading' })); load() }}>
          Refresh
        </Button>
      </div>

      {state.status === 'loading' && <p className="text-ink-muted" role="status">Loading your runs…</p>}

      {state.status === 'error' && (
        <Notice tone="error">
          {state.message}{' '}
          <button type="button" className="cursor-pointer font-semibold underline" onClick={() => { setState((s) => ({ ...s, status: 'loading' })); load() }}>
            Try again
          </button>
        </Notice>
      )}

      {state.status === 'ready' && state.runs.length === 0 && (
        <div className="hold space-y-2 bg-card p-8 text-center">
          <p className="font-heading text-xl">No runs yet</p>
          <p className="text-sm text-ink-muted">Open a workflow and press Run. Each run shows up here, step by step.</p>
          <Link to="/workflows" className="inline-block pt-2 text-sm font-semibold text-accent hover:underline">Go to your workflows</Link>
        </div>
      )}

      {state.status === 'ready' && state.runs.length > 0 && (
        <div className="hold overflow-hidden bg-card">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-line bg-paper text-xs text-ink-muted">
              <tr>
                <th className="px-4 py-2 font-semibold">Workflow</th>
                <th className="px-4 py-2 font-semibold">Result</th>
                <th className="px-4 py-2 font-semibold">Started</th>
                <th className="px-4 py-2 font-semibold">How</th>
                <th className="px-4 py-2 font-semibold">Took</th>
              </tr>
            </thead>
            <tbody>
              {state.runs.map((run) => (
                <tr
                  key={run.log_id}
                  onClick={() => navigate(`/runs/${run.log_id}`)}
                  className="cursor-pointer border-b border-line transition-colors last:border-0 hover:bg-mist/50"
                >
                  <td className={`px-4 py-3 ${EDGE[run.status] ?? ''}`}>
                    <Link to={`/runs/${run.log_id}`} className="font-semibold text-ink hover:text-accent" onClick={(e) => e.stopPropagation()}>
                      {run.workflow_title || 'Untitled workflow'}
                    </Link>
                    {run.status === 'failed' && (
                      <p className="mt-0.5 text-xs text-error">
                        {catalogue[run.error_category]?.title ?? run.error_summary ?? 'Something went wrong.'}
                      </p>
                    )}
                  </td>
                  <td className="px-4 py-3"><StatusLabel status={run.status}>{stateWords(run.status)}</StatusLabel></td>
                  <td className="px-4 py-3 text-ink-muted">{whenWords(run.started_at ?? run.queued_at)}</td>
                  <td className="px-4 py-3 text-ink-muted">{triggerWords(run.trigger_type)}</td>
                  <td className="px-4 py-3 font-mono text-xs text-ink-muted">{durationWords(run.duration_ms)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}