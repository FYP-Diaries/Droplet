// The workflow editor at /workflows/:workflowId. Loads one workflow and puts
// the parts into Fayzan's EditorFrame (UI direction v1):
//   left   (Files)    : two tabs, "Add a step" and "Workflows"
//   centre            : Save / Validate / Run / Activate, then the canvas
//   right  (Settings) : the selected step's form (Fayzan's FormDrawer, Module II)
//   bottom (Status)   : the status strip in the header, problems and run progress
// The top bar comes from AppShell.
import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { Notice } from '@/components/ui'
import EditorFrame from '@/components/layout/EditorFrame'
import Canvas from '@/components/canvas/Canvas'
import FormDrawer from '@/components/drawers/FormDrawer'
import Controls from '@/components/canvas/Controls'
import NodePalette from '@/components/canvas/NodePalette'
import StatusRow, { Strip } from '@/components/editor/StatusRow'
import { syncTimezone } from '@/lib/timezone'
import { listWorkflows } from '@/services/workflowService'
import { useWorkflowStore } from '@/store/workflowStore'

function WorkflowList({ currentId }) {
  const [items, setItems] = useState([])
  useEffect(() => {
    listWorkflows().then(setItems).catch(() => setItems([]))
  }, [currentId])
  return (
    <ul className="px-2 py-2">
      {items.map((wf) => (
        <li key={wf.workflow_id}>
          <Link
            to={`/workflows/${wf.workflow_id}`}
            aria-current={wf.workflow_id === currentId ? 'page' : undefined}
            className={`block truncate rounded-md px-2.5 py-1.5 text-sm ${wf.workflow_id === currentId ? 'bg-card font-semibold text-ink shadow-xs' : 'text-ink hover:bg-card'}`}
          >
            {wf.title}
          </Link>
        </li>
      ))}
    </ul>
  )
}

const TABS = [
  { id: 'steps', label: 'Add a step' },
  { id: 'workflows', label: 'Workflows' },
]

// The left panel: one tab at a time, so the step list has room to breathe.
// The chosen tab is remembered in this browser.
function LeftTabs({ currentId }) {
  const [tab, setTab] = useState(() => localStorage.getItem('droplet.leftTab') ?? 'steps')
  const choose = (id) => {
    setTab(id)
    localStorage.setItem('droplet.leftTab', id)
  }
  return (
    <div>
      {/* Sticky, so the tabs stay in view while the step list scrolls. */}
      <div className="sticky top-0 z-10 bg-mist px-3 pt-3 pb-1">
        <div role="tablist" aria-label="Left panel" className="flex rounded-lg bg-line/60 p-0.5">
          {TABS.map((t) => (
            <button
              key={t.id}
              type="button"
              role="tab"
              id={`left-tab-${t.id}`}
              aria-selected={tab === t.id}
              aria-controls={`left-panel-${t.id}`}
              onClick={() => choose(t.id)}
              className={`flex-1 cursor-pointer whitespace-nowrap rounded-md px-2 py-1 text-sm transition ${
                tab === t.id ? 'bg-card font-semibold text-ink shadow-xs' : 'text-ink-muted hover:text-ink'
              }`}
            >
              {t.label}
            </button>
          ))}
        </div>
      </div>
      <div role="tabpanel" id={`left-panel-${tab}`} aria-labelledby={`left-tab-${tab}`}>
        {tab === 'steps' ? <NodePalette /> : <WorkflowList currentId={currentId} />}
      </div>
    </div>
  )
}

export default function Editor() {
  const { workflowId } = useParams()
  const loadCatalogue = useWorkflowStore((s) => s.loadCatalogue)
  const open = useWorkflowStore((s) => s.open)
  const loaded = useWorkflowStore((s) => s.workflow?.workflow_id === workflowId)
  const [error, setError] = useState(null)

  useEffect(() => {
    syncTimezone()
  }, [])

  useEffect(() => {
    Promise.all([loadCatalogue(), open(workflowId)]).catch((e) => setError({ id: workflowId, message: e.message }))
  }, [workflowId, loadCatalogue, open])

  return (
    <EditorFrame
      left={<LeftTabs currentId={workflowId} />}
      center={
        <div className="flex h-full flex-col">
          {error?.id === workflowId && <div className="p-4"><Notice tone="error">{error.message}</Notice></div>}
          {loaded && <Controls />}
          <div className="min-h-0 flex-1">{loaded && <Canvas />}</div>
        </div>
      }
      right={loaded ? <FormDrawer /> : null}
      bottom={loaded ? <StatusRow /> : null}
      bottomExtra={loaded ? <Strip /> : null}
    />
  )
}
