// Workflows home (after login, at /workflows): the user's workflows as a
// simple list. Each row shows the logos of the apps it uses, its name, how it
// starts, its status and its last run. "New workflow" sits top right and
// opens the templates. No analytics cards (UI direction v1).
// The top bar (wordmark, tabs, Log out) comes from AppShell.
import { useEffect, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { Plus } from 'lucide-react'
import { Button, Notice, StatusLabel } from '@/components/ui'
import AppIcon from '@/components/common/AppIcon'
import TemplateSelector from '@/components/canvas/TemplateSelector'
import { syncTimezone } from '@/lib/timezone'
import { deleteWorkflow, getLastRuns, listWorkflows } from '@/services/workflowService'

// The logos of the apps a workflow uses; a plain Start icon when it uses none.
function AppLogos({ apps = [] }) {
  if (apps.length === 0) return <AppIcon typeId="trigger.manual" size={16} />
  return (
    <span className="flex -space-x-1.5">
      {apps.map((p) => (
        <AppIcon key={p} provider={p} size={16} className="ring-2 ring-card" />
      ))}
    </span>
  )
}

const when = (iso) => (iso ? new Date(iso).toLocaleString([], { dateStyle: 'medium', timeStyle: 'short' }) : 'Never')

export default function Dashboard() {
  const [workflows, setWorkflows] = useState(null)
  const [lastRuns, setLastRuns] = useState({})
  const [error, setError] = useState(null)
  // /workflows?new=1 (from Home's "New workflow") opens the templates straight away.
  const [params] = useSearchParams()
  const [choosing, setChoosing] = useState(params.get('new') === '1')
  const [confirming, setConfirming] = useState(null) // workflow_id being deleted

  const [reloadKey, setReloadKey] = useState(0)
  const load = () => setReloadKey((k) => k + 1)

  useEffect(() => {
    syncTimezone()
  }, [])

  useEffect(() => {
    Promise.all([listWorkflows(), getLastRuns()])
      .then(([list, runs]) => {
        setWorkflows(list)
        setLastRuns(runs)
      })
      .catch((e) => setError(e.message))
  }, [reloadKey])

  // Baseline 2.6: the user chooses whether to keep the run history.
  async function remove(wf, keepHistory) {
    try {
      await deleteWorkflow(wf.workflow_id, keepHistory)
      setConfirming(null)
      load()
    } catch (e) {
      setError(e.message)
    }
  }

  return (
    <div className="h-full overflow-y-auto">
      <div className="mx-auto max-w-5xl space-y-5 p-6">
        <div className="flex items-center justify-between gap-4">
          <h1 className="text-2xl font-semibold text-ink">Your workflows</h1>
          {!choosing && (
            <Button onClick={() => setChoosing(true)}>
              <span className="flex items-center gap-1.5">
                <Plus size={16} aria-hidden="true" />
                New workflow
              </span>
            </Button>
          )}
        </div>
        {error && <Notice tone="error">{error}</Notice>}
        {choosing && <TemplateSelector onCancel={() => setChoosing(false)} />}

        {workflows === null && !error && <p className="text-sm text-ink-muted">Loading your workflows…</p>}

        {workflows?.length === 0 && !choosing && (
          <div className="rounded-xl border border-dashed border-line bg-card px-6 py-10 text-center">
            <p className="text-lg font-semibold text-ink">No workflows yet</p>
            <p className="mx-auto mt-1 max-w-sm text-sm text-ink-muted">
              Start from a ready-made template, such as sending a Slack message, and change it to fit.
            </p>
            <Button className="mt-4" onClick={() => setChoosing(true)}>Choose a template</Button>
          </div>
        )}

        {workflows?.length > 0 && (
          <ul className="divide-y divide-line overflow-hidden rounded-xl border border-line bg-card">
            {workflows.map((wf) => {
              const run = lastRuns[wf.workflow_id]
              return (
                <li key={wf.workflow_id} className="flex flex-wrap items-center gap-x-6 gap-y-2 px-4 py-3 hover:bg-mist">
                  <div className="flex min-w-[14rem] flex-1 items-center gap-3">
                    <AppLogos apps={wf.apps} />
                    <div className="min-w-0">
                      <Link to={`/workflows/${wf.workflow_id}`} className="block truncate font-semibold text-ink hover:text-accent hover:underline">
                        {wf.title}
                      </Link>
                      <p className="text-xs text-ink-muted">Starts when you press Run</p>
                    </div>
                  </div>
                  <StatusLabel status={wf.is_valid ? 'valid' : 'draft'} />
                  <div className="w-60 text-sm text-ink-muted">
                    <span className="sr-only">Last run: </span>
                    {run ? (
                      <span className="flex items-center gap-2">
                        <StatusLabel status={run.status} />
                        {when(run.queued_at)}
                      </span>
                    ) : (
                      'Not run yet'
                    )}
                  </div>
                  <div className="ml-auto text-right">
                    {confirming === wf.workflow_id ? (
                      <span className="flex justify-end gap-3">
                        <Button variant="link" onClick={() => remove(wf, true)}>Delete, keep history</Button>
                        <Button variant="link" className="!text-error" onClick={() => remove(wf, false)}>Delete all</Button>
                        <Button variant="link" onClick={() => setConfirming(null)}>Cancel</Button>
                      </span>
                    ) : (
                      <Button variant="link" onClick={() => setConfirming(wf.workflow_id)}>Delete</Button>
                    )}
                  </div>
                </li>
              )
            })}
          </ul>
        )}
      </div>
    </div>
  )
}