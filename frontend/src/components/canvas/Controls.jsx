// The editor's top strip: the workflow's name (edit it in place), whether
// it is saved, and the Save, Validate, Run and Activate buttons (SRDS).
// Save never blocks. Validate saves any unsaved change, then runs the same
// check autosave runs, and lists
// problems in the bottom row. Run checks first, too. Activate is only for
// workflows that start by themselves, on a schedule or from an app; a manual one
// is run, never activated, so the button stays disabled and says why. Once
// on, the button reads "Switch off" and the next planned time shows beside it.
import { Check, CircleAlert, LoaderCircle, Pencil, Play } from 'lucide-react'
import { Button } from '@/components/ui'
import { useWorkflowStore } from '@/store/workflowStore'

const SAVE_STATES = {
  saved: { word: 'Saved', Icon: Check, tone: 'text-ink-muted' },
  unsaved: { word: 'Not saved yet', Icon: null, tone: 'text-ink-muted' },
  saving: { word: 'Saving…', Icon: LoaderCircle, tone: 'text-ink-muted' },
  error: { word: 'Could not save', Icon: CircleAlert, tone: 'text-error' },
}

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
  const appStart = useWorkflowStore((s) => s.nodes.some((n) => n.data.node_type === 'trigger' && n.data.provider))
  const canActivate = triggerKind === 'schedule' || appStart
  const toggleActive = useWorkflowStore((s) => s.toggleActive)
  const activating = useWorkflowStore((s) => s.activating)
  const schedule = useWorkflowStore((s) => s.schedule)

  if (!workflow) return null
  const saved = SAVE_STATES[saveState] ?? SAVE_STATES.saved
  return (
    // The name takes all the room it needs and wraps to a second row of
    // buttons on narrow screens, so it is never cut off.
    <div className="flex flex-wrap items-center gap-x-4 gap-y-2 border-b border-line bg-card px-4 py-2.5">
      <div className="group flex min-w-[16rem] max-w-full flex-[1_1_auto] items-center gap-1.5">
        <label className="sr-only" htmlFor="workflow-title">Workflow name</label>
        <input
          id="workflow-title"
          value={workflow.title}
          onChange={(e) => setTitle(e.target.value)}
          title="Click to rename"
          className="field-sizing-content max-w-full min-w-0 rounded-md border border-transparent bg-transparent px-2 py-1 text-lg font-semibold text-ink hover:border-line focus-visible:border-accent focus-visible:outline-none"
        />
        <Pencil size={15} aria-hidden="true" className="shrink-0 text-ink-muted opacity-0 transition group-hover:opacity-100" />
      </div>

      <div className="flex shrink-0 items-center gap-2">
        <span className={`mr-1 flex items-center gap-1 text-xs ${saved.tone}`} aria-live="polite">
          {saved.Icon && <saved.Icon size={13} aria-hidden="true" className={saveState === 'saving' ? 'animate-spin' : ''} />}
          {saved.word}
        </span>
        <Button variant="secondary" onClick={save} disabled={saveState === 'saving'}>Save</Button>
        <Button variant="secondary" onClick={saveState === 'saved' ? check : save} loading={checking}>Validate</Button>
        {workflow.is_active && (
          <span className="flex items-center gap-1 text-xs font-medium text-success" title={schedule?.next_run_at ? `Next run: ${new Date(schedule.next_run_at).toLocaleString()}` : undefined}>
            <span className="h-2 w-2 rounded-full bg-success" aria-hidden="true" />
            On{schedule?.summary ? ` · ${schedule.summary}` : ''}
          </span>
        )}
        <Button
          variant="secondary"
          onClick={toggleActive}
          loading={activating}
          disabled={!canActivate && !workflow.is_active}
          title={
            workflow.is_active
              ? 'Stop this workflow from starting by itself.'
              : canActivate
                ? 'Let this workflow start by itself.'
                : 'Only workflows that start by themselves can be switched on. Use Run for this one.'
          }
        >
          {workflow.is_active ? 'Switch off' : 'Activate'}
        </Button>
        {/* Run is the one strong button, so it sits last, where the eye ends. */}
        <Button
          onClick={startRun}
          loading={running}
          disabled={appStart}
          title={appStart ? 'This workflow starts when something new happens in the app. Use Activate.' : undefined}
        >
          <span className="flex items-center gap-1.5">
            <Play size={14} aria-hidden="true" className="fill-current" />
            Run
          </span>
        </Button>
      </div>
    </div>
  )
}