// The workflow editor at /workflows/:workflowId. Loads one workflow and puts
// the parts into Fayzan's EditorFrame (UI direction v1):
//   left   (Files)    : your workflows, then the steps you can add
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

const HEADING = 'px-4 pt-3 font-mono text-xs uppercase tracking-wide text-ink-muted'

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
            className={`block truncate rounded-sm px-2 py-1 text-sm ${wf.workflow_id === currentId ? 'bg-card font-semibold text-ink' : 'text-ink hover:bg-card'}`}
          >
            {wf.title}
          </Link>
        </li>
      ))}
    </ul>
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
      left={
        <>
          <h3 className={HEADING}>Workflows</h3>
          <WorkflowList currentId={workflowId} />
          <h3 className={`border-t border-line ${HEADING}`}>Add a step</h3>
          <NodePalette />
        </>
      }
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