// The React Flow canvas (Module I). It fills whatever box it is placed in,
// so it grows when the side bars collapse.
//   * Drag a step from the left bar onto the canvas, or click it there.
//   * Drag from a step's right dot to another step's left dot to wire them.
//   * Select a step or wire and press Delete to remove it.
//   * Right-click a step for Open settings, Duplicate and Delete.
//   * The toolbar (top-left) has zoom, fit, grid, snap, minimap, tidy up,
//     undo and redo, and the keyboard shortcuts.
// Wires with a problem are drawn red with a "!" that explains it.
// All state lives in the workflow store; this file only draws it.
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { Background, BackgroundVariant, MiniMap, ReactFlow, ReactFlowProvider, useReactFlow } from '@xyflow/react'
import '@xyflow/react/dist/style.css'
import DropletMark from '@/components/brand/DropletMark'
import CanvasToolbar from '@/components/canvas/CanvasToolbar'
import FlagEdge from '@/components/canvas/FlagEdge'
import RunSplash from '@/components/canvas/RunSplash'
import StepMenu from '@/components/canvas/StepMenu'
import AINode from '@/components/nodes/AINode'
import ActionNode from '@/components/nodes/ActionNode'
import ConditionNode from '@/components/nodes/ConditionNode'
import LoopNode from '@/components/nodes/LoopNode'
import TriggerNode from '@/components/nodes/TriggerNode'
import { wireProblems } from '@/lib/wireproblems'
import { useWorkflowStore } from '@/store/workflowStore'

// One drawing per kind of step; the names match node_type in the database.
const nodeTypes = {
  trigger: TriggerNode,
  action: ActionNode,
  condition: ConditionNode,
  loop: LoopNode,
  ai_agent: AINode,
}
const edgeTypes = { flag: FlagEdge }
export const DRAG_TYPE = 'application/droplet-step'
const GRID = 16

// Typing in a form field should never trigger canvas shortcuts.
const typing = (e) => ['INPUT', 'TEXTAREA', 'SELECT'].includes(e.target.tagName) || e.target.isContentEditable

function FlowArea({ wrapper }) {
  const nodes = useWorkflowStore((s) => s.nodes)
  const edges = useWorkflowStore((s) => s.edges)
  const prefs = useWorkflowStore((s) => s.prefs)
  const onNodesChange = useWorkflowStore((s) => s.onNodesChange)
  const onEdgesChange = useWorkflowStore((s) => s.onEdgesChange)
  const onConnect = useWorkflowStore((s) => s.onConnect)
  const isValidConnection = useWorkflowStore((s) => s.isValidConnection)
  const addStep = useWorkflowStore((s) => s.addStep)
  const focusRequest = useWorkflowStore((s) => s.focusRequest)
  const definitionFor = useWorkflowStore((s) => s.definitionFor)
  const { screenToFlowPosition, setCenter, getNode, fitView } = useReactFlow()
  const [menu, setMenu] = useState(null) // { id, x, y } for the right-click menu
  const [showHelp, setShowHelp] = useState(false)

  // Centre on a node when the guide bar or the problems list asks for it.
  useEffect(() => {
    if (!focusRequest) return
    const node = getNode(focusRequest.id)
    if (node) setCenter(node.position.x + 120, node.position.y + 40, { zoom: 1.1, duration: 400 })
  }, [focusRequest, getNode, setCenter])

  // Keyboard shortcuts: undo, redo, duplicate, fit, help.
  useEffect(() => {
    const onKey = (e) => {
      if (typing(e)) return
      const store = useWorkflowStore.getState()
      const mod = e.ctrlKey || e.metaKey
      const key = e.key.toLowerCase()
      if (mod && key === 'z' && !e.shiftKey) store.undo()
      else if (mod && (key === 'y' || (key === 'z' && e.shiftKey))) store.redo()
      else if (mod && key === 'd' && store.selectedNodeId) store.duplicateNode(store.selectedNodeId)
      else if (e.shiftKey && e.code === 'Digit1') fitView({ duration: 300, maxZoom: 1.1 })
      else if (e.key === '?') setShowHelp((v) => !v)
      else return
      e.preventDefault()
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [fitView])

  // Wires with a problem are drawn by FlagEdge.
  const shownEdges = useMemo(() => {
    const flagged = wireProblems(nodes, edges, definitionFor)
    return edges.map((e) => (flagged[e.id] ? { ...e, type: 'flag', data: { ...e.data, problem: flagged[e.id] } } : e))
  }, [nodes, edges, definitionFor])

  const onDragOver = useCallback((event) => {
    event.preventDefault()
    event.dataTransfer.dropEffect = 'move'
  }, [])

  const onDrop = useCallback(
    (event) => {
      event.preventDefault()
      const typeId = event.dataTransfer.getData(DRAG_TYPE)
      if (typeId) addStep(typeId, screenToFlowPosition({ x: event.clientX - 120, y: event.clientY - 30 }))
    },
    [addStep, screenToFlowPosition],
  )

  const onNodeContextMenu = (event, node) => {
    event.preventDefault()
    const box = wrapper.current.getBoundingClientRect()
    setMenu({ id: node.id, x: Math.min(event.clientX - box.left, box.width - 200), y: Math.min(event.clientY - box.top, box.height - 130) })
  }
  const closeMenu = useCallback(() => setMenu(null), [])

  return (
    <>
      <ReactFlow
        nodes={nodes}
        edges={shownEdges}
        nodeTypes={nodeTypes}
        edgeTypes={edgeTypes}
        onNodesChange={onNodesChange}
        onEdgesChange={onEdgesChange}
        onConnect={onConnect}
        isValidConnection={isValidConnection}
        onDragOver={onDragOver}
        onDrop={onDrop}
        onNodeContextMenu={onNodeContextMenu}
        onPaneClick={closeMenu}
        deleteKeyCode={['Backspace', 'Delete']}
        snapToGrid={prefs.snap}
        snapGrid={[GRID, GRID]}
        defaultEdgeOptions={{ style: { stroke: 'var(--color-ink)', strokeWidth: 1.5 } }}
        fitView
        fitViewOptions={{ maxZoom: 1.1 }}
        proOptions={{ hideAttribution: true }}
      >
        {prefs.grid !== 'off' && (
          <Background
            variant={prefs.grid === 'lines' ? BackgroundVariant.Lines : BackgroundVariant.Dots}
            gap={GRID}
            size={prefs.grid === 'lines' ? 0.5 : 1}
            color="var(--color-line)"
          />
        )}
        {prefs.minimap && (
          <MiniMap position="bottom-right" pannable zoomable ariaLabel="Minimap" nodeColor="var(--color-line)" maskColor="rgb(0 0 0 / 0.06)" />
        )}
        <CanvasToolbar showHelp={showHelp} setShowHelp={setShowHelp} />
      </ReactFlow>
      {menu && <StepMenu menu={menu} onClose={closeMenu} />}
    </>
  )
}

// Shown on an empty canvas: one friendly line and the one thing to do.
function EmptyCanvas() {
  const addStep = useWorkflowStore((s) => s.addStep)
  const canStart = useWorkflowStore((s) => Boolean(s.catalogue?.byId['trigger.manual']))
  return (
    <div className="pointer-events-none absolute inset-0 flex items-center justify-center">
      <div className="pointer-events-auto max-w-sm rounded-2xl border border-dashed border-line bg-card/90 px-6 py-6 text-center shadow-sm">
        <DropletMark size={40} className="mx-auto" />
        <p className="mt-3 text-lg font-semibold text-ink">Every workflow starts with a single drop</p>
        <p className="mt-1 text-sm text-ink-muted">
          Add a start step, then drag in the steps you want, like a Slack message or a new row in a sheet.
        </p>
        <button
          type="button"
          disabled={!canStart}
          onClick={() => addStep('trigger.manual', { x: 80, y: 160 })}
          className="mt-4 cursor-pointer rounded-lg bg-accent px-4 py-2 text-sm font-semibold text-white hover:bg-accent-hover disabled:opacity-50"
        >
          Add &ldquo;Run by hand&rdquo;
        </button>
      </div>
    </div>
  )
}

export default function Canvas() {
  const empty = useWorkflowStore((s) => s.nodes.length === 0)
  const wrapper = useRef(null)
  return (
    <div ref={wrapper} className="relative h-full w-full bg-paper">
      <ReactFlowProvider>
        <FlowArea wrapper={wrapper} />
      </ReactFlowProvider>
      {empty && <EmptyCanvas />}
      <RunSplash />
    </div>
  )
}