// The editor's top strip: the workflow's name (edit it in place), whether
// it is saved, and the Save, Validate, Run and Activate buttons (SRDS).
// Save never blocks. Validate saves any unsaved change, then runs the same
// check autosave runs, and lists
// problems in the bottom row. Run checks first, too. Activate is only for
// schedule or app-event triggers (Baseline 2.3); a manual workflow is run,
// never activated, so the button stays disabled and says why.
import { Button } from '@/components/ui'
import { useWorkflowStore } from '@/store/workflowStore'

const SAVE_WORDS = { saved: 'Saved', unsaved: 'Not saved yet', saving: 'Saving…', error: 'Could not save' }

export default function Controls() {
  const workflow = useWorkflowStore((s) => s.workflow)
  const saveState = useWorkflowStore((s) => s.saveState)
  const running = useWorkflowStore((s) => s.run && !['success', 'failed', 'cancelled', 'timed_out'].includes(s.run.status))
  const setTitle = useWorkflowStore((s) => s.setTitle)
  const save = useWorkflowStore((s) => s.save)
  const startRun = useWorkflowStore((s) => s.startRun)
  const check = useWorkflowStore((s) => s.check)
  const checking = useWorkflowStore((s) => s.checking)
  const triggerKind = useWorkflowStore((s) => s.nodes.find((n) => n.data.node_type === 'trigger')?.data.action_name ?? null)
  const canActivate = !!triggerKind && triggerKind !== 'manual'

  if (!workflow) return null
  return (
    <div className="flex items-center gap-3 border-b border-line bg-card px-4 py-2">
      <label className="sr-only" htmlFor="workflow-title">Workflow name</label>
      <input
        id="workflow-title"
        value={workflow.title}
        onChange={(e) => setTitle(e.target.value)}
        className="min-w-0 flex-1 rounded-sm border border-transparent bg-transparent px-2 py-1 text-lg font-semibold text-ink hover:border-line focus-visible:border-accent focus-visible:outline-none"
      />
      <span className={`font-mono text-xs ${saveState === 'error' ? 'text-error' : 'text-ink-muted'}`} aria-live="polite">
        {SAVE_WORDS[saveState]}
      </span>
      <Button variant="secondary" onClick={save} disabled={saveState === 'saving'}>Save</Button>
      <Button variant="secondary" onClick={saveState === 'saved' ? check : save} loading={checking}>Validate</Button>
      <Button onClick={startRun} loading={running}>Run</Button>
      <Button
        variant="secondary"
        disabled // schedules and app events come after 12 December, so nothing can be activated yet
        title={canActivate ? 'Activating schedules and app events comes after 12 December.' : 'Only workflows that start on a schedule or an app event can be activated. Use Run for this one.'}
      >
        Activate
      </Button>
    </div>
  )
}