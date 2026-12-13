// The React Flow canvas (Module I). It fills whatever box it is placed in,
// so it grows when the side bars collapse.
//   * Drag a step from the left bar onto the canvas, or click it there.
//   * Drag from a step's right edge to another step's left edge to wire them.
//   * Select a step or wire and press Delete or Backspace to remove it.
// All state lives in the workflow store; this file only draws it.
import { useCallback, useEffect } from 'react'
import { Background, BackgroundVariant, Controls, ReactFlow, ReactFlowProvider, useReactFlow } from '@xyflow/react'
import '@xyflow/react/dist/style.css'
import AINode from '@/components/nodes/AINode'
import ActionNode from '@/components/nodes/ActionNode'
import ConditionNode from '@/components/nodes/ConditionNode'
import LoopNode from '@/components/nodes/LoopNode'
import TriggerNode from '@/components/nodes/TriggerNode'
import { useWorkflowStore } from '@/store/workflowStore'

// One drawing per kind of step; the names match node_type in the database.
const nodeTypes = {
  trigger: TriggerNode,
  action: ActionNode,
  condition: ConditionNode,
  loop: LoopNode,
  ai_agent: AINode,
}
export const DRAG_TYPE = 'application/droplet-step'

function FlowArea() {
  const nodes = useWorkflowStore((s) => s.nodes)
  const edges = useWorkflowStore((s) => s.edges)
  const onNodesChange = useWorkflowStore((s) => s.onNodesChange)
  const onEdgesChange = useWorkflowStore((s) => s.onEdgesChange)
  const onConnect = useWorkflowStore((s) => s.onConnect)
  const isValidConnection = useWorkflowStore((s) => s.isValidConnection)
  const addStep = useWorkflowStore((s) => s.addStep)
  const focusRequest = useWorkflowStore((s) => s.focusRequest)
  const { screenToFlowPosition, setCenter, getNode } = useReactFlow()

  // Centre on a node when the bottom row's validation list asks for it.
  useEffect(() => {
    if (!focusRequest) return
    const node = getNode(focusRequest.id)
    if (node) setCenter(node.position.x + 112, node.position.y + 40, { zoom: 1.1, duration: 400 })
  }, [focusRequest, getNode, setCenter])

  const onDragOver = useCallback((event) => {
    event.preventDefault()
    event.dataTransfer.dropEffect = 'move'
  }, [])

  const onDrop = useCallback(
    (event) => {
      event.preventDefault()
      const typeId = event.dataTransfer.getData(DRAG_TYPE)
      if (typeId) addStep(typeId, screenToFlowPosition({ x: event.clientX - 112, y: event.clientY - 30 }))
    },
    [addStep, screenToFlowPosition],
  )

  return (
    <ReactFlow
      nodes={nodes}
      edges={edges}
      nodeTypes={nodeTypes}
      onNodesChange={onNodesChange}
      onEdgesChange={onEdgesChange}
      onConnect={onConnect}
      isValidConnection={isValidConnection}
      onDragOver={onDragOver}
      onDrop={onDrop}
      deleteKeyCode={['Backspace', 'Delete']}
      defaultEdgeOptions={{ style: { stroke: 'var(--ink)', strokeWidth: 1.5 } }}
      fitView
      fitViewOptions={{ maxZoom: 1.1 }}
      proOptions={{ hideAttribution: true }}
    >
      <Background variant={BackgroundVariant.Dots} gap={16} size={1} color="var(--line)" />
      <Controls showInteractive={false} position="bottom-right" />
    </ReactFlow>
  )
}

export default function Canvas() {
  const empty = useWorkflowStore((s) => s.nodes.length === 0)
  return (
    <div className="relative h-full w-full bg-paper">
      <ReactFlowProvider>
        <FlowArea />
      </ReactFlowProvider>
      {empty && (
        <p className="pointer-events-none absolute inset-x-0 top-1/3 text-center text-ink-muted">
          Start by adding a trigger from the list on the left.
        </p>
      )}
    </div>
  )
}