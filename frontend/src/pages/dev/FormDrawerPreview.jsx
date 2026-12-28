// Developer-only preview of the step settings form, with a sample workflow and
// no login: /styleguide/form?step=slack (or trigger, condition, drive). Needs the backend
// running for the catalogue and the checks.
import { useEffect, useState } from 'react'
import Canvas from '@/components/canvas/Canvas'
import FormDrawer from '@/components/drawers/FormDrawer'
import EditorFrame from '@/components/layout/EditorFrame'
import TopBar from '@/components/layout/TopBar'
import { useWorkflowStore } from '@/store/workflowStore'

const SAMPLE_NODES = [
  { id: 'trigger', type: 'trigger', position: { x: 40, y: 120 }, data: { node_type: 'trigger', provider: null, action_name: 'manual', connection_id: null, config: {} } },
  { id: 'condition', type: 'condition', position: { x: 340, y: 120 }, data: { node_type: 'condition', provider: null, action_name: null, connection_id: null, config: { match: 'all' } } },
  { id: 'slack', type: 'action', position: { x: 660, y: 60 }, data: { node_type: 'action', provider: 'slack', action_name: 'send_channel_message', connection_id: null, config: { message: [{ text: 'Run started at ' }, { chip: { node_id: 'trigger', output: 'started_at' } }], on_failure: 'stop' } } },
  { id: 'drive', type: 'action', position: { x: 660, y: 220 }, data: { node_type: 'action', provider: 'google_drive', action_name: 'upload_file', connection_id: null, config: { folder: 'root' } } },
]
const SAMPLE_EDGES = [
  { id: 'e1', source: 'trigger', target: 'condition', sourceHandle: 'main' },
  { id: 'e2', source: 'condition', target: 'slack', sourceHandle: 'true' },
  { id: 'e3', source: 'condition', target: 'drive', sourceHandle: 'false' },
]

export default function FormDrawerPreview() {
  const [ready, setReady] = useState(false)
  useEffect(() => {
    const step = new URLSearchParams(window.location.search).get('step') ?? 'slack'
    useWorkflowStore
      .getState()
      .loadCatalogue()
      .then(() => {
        useWorkflowStore.setState({
          workflow: { workflow_id: 'preview', title: 'Preview', is_valid: false, is_active: false, version: 1 },
          nodes: SAMPLE_NODES,
          edges: SAMPLE_EDGES,
          markChanged: () => {}, // the preview never saves
          // Sample problems, so the top of the form shows a "To do" and a "Fix" (demo-eve F3).
          validation: {
            is_valid: false,
            problems: [
              { level: 'todo', code: 'missing_field', message: 'Fill in Channel in “Send a message to a channel”.', node_id: 'slack', field: 'channel' },
              { level: 'error', code: 'bad_reference', message: 'The message uses a value from a step that runs later. Pick a value from an earlier step.', node_id: 'slack', field: 'message' },
            ],
          },
        })
        useWorkflowStore.getState().selectNode(step)
        setReady(true)
      })
  }, [])
  return (
    <div className="flex h-screen flex-col bg-paper">
      <TopBar />
      <div className="min-h-0 flex-1">

          <EditorFrame
            left={<p className="p-4 text-sm text-ink-muted">Preview</p>}
            center={ready ? <Canvas /> : null}
            right={ready ? <FormDrawer /> : null}
            bottom={<p className="p-4 text-sm text-ink-muted">Preview</p>}
          />

      </div>
    </div>
  )
}