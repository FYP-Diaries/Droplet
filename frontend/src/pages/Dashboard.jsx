// Workflows home (after login, at /workflows): a plain list of the user's
// workflows with name, trigger in words, status in words and last run.
// "New workflow" is the first row. No analytics cards (UI direction v1).
// The top bar (wordmark, tabs, Log out) comes from AppShell.
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { Button, Notice, StatusLabel } from '@/components/ui'
import TemplateSelector from '@/components/canvas/TemplateSelector'
import { syncTimezone } from '@/lib/timezone'
import { deleteWorkflow, getLastRuns, listWorkflows } from '@/services/workflowService'

const when = (iso) => (iso ? new Date(iso).toLocaleString([], { dateStyle: 'medium', timeStyle: 'short' }) : 'Never')

export default function Dashboard() {
  const [workflows, setWorkflows] = useState(null)
  const [lastRuns, setLastRuns] = useState({})
  const [error, setError] = useState(null)
  const [choosing, setChoosing] = useState(false)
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
      <div className="mx-auto max-w-5xl space-y-4 p-6">
        <h1 className="text-xl font-semibold text-ink">Your workflows</h1>
        {error && <Notice tone="error">{error}</Notice>}
        {choosing && <TemplateSelector onCancel={() => setChoosing(false)} />}
        <table className="hold w-full bg-card text-left text-sm">
          <thead className="border-b border-line font-mono text-xs uppercase tracking-wide text-ink-muted">
            <tr>
              <th className="px-4 py-2 font-semibold">Name</th>
              <th className="px-4 py-2 font-semibold">Starts</th>
              <th className="px-4 py-2 font-semibold">Status</th>
              <th className="px-4 py-2 font-semibold">Last run</th>
              <th className="px-4 py-2"><span className="sr-only">Actions</span></th>
            </tr>
          </thead>
          <tbody>
            <tr className="border-b border-line">
              <td colSpan={5} className="px-4 py-3">
                <Button onClick={() => setChoosing(true)} disabled={choosing}>New workflow</Button>
              </td>
            </tr>
            {workflows === null && !error && (
              <tr><td colSpan={5} className="px-4 py-6 text-ink-muted">Loading your workflows…</td></tr>
            )}
            {workflows?.length === 0 && (
              <tr><td colSpan={5} className="px-4 py-6 text-ink-muted">No workflows yet. Start one from a template above.</td></tr>
            )}
            {workflows?.map((wf) => {
              const run = lastRuns[wf.workflow_id]
              return (
                <tr key={wf.workflow_id} className="border-b border-line last:border-0 hover:bg-mist">
                  <td className="px-4 py-3">
                    <Link to={`/workflows/${wf.workflow_id}`} className="font-semibold text-accent hover:underline">{wf.title}</Link>
                  </td>
                  <td className="px-4 py-3 text-ink">When you press Run</td>
                  <td className="px-4 py-3"><StatusLabel status={wf.is_valid ? 'valid' : 'draft'} /></td>
                  <td className="px-4 py-3 text-ink">
                    {run ? <span className="flex items-center gap-2"><StatusLabel status={run.status} />{when(run.queued_at)}</span> : 'Never'}
                  </td>
                  <td className="px-4 py-3 text-right">
                    {confirming === wf.workflow_id ? (
                      <span className="flex justify-end gap-3">
                        <Button variant="link" onClick={() => remove(wf, true)}>Delete, keep history</Button>
                        <Button variant="link" className="!text-error" onClick={() => remove(wf, false)}>Delete all</Button>
                        <Button variant="link" onClick={() => setConfirming(null)}>Cancel</Button>
                      </span>
                    ) : (
                      <Button variant="link" onClick={() => setConfirming(wf.workflow_id)}>Delete</Button>
                    )}
                  </td>
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>
    </div>
  )
}