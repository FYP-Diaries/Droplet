// The editor's state (Zustand): the open workflow, its nodes and wires on the
// canvas, the selected node, and save / check / run progress.
//
// How saving works:
//   * Any change to nodes, wires, positions or the title marks the workflow
//     "unsaved" and starts a 1.5 second timer; when it runs out, the whole
//     graph is saved in one call (auto-save). The Save button saves at once.
//   * Saving never blocks, even when the workflow has problems.
//   * The database decides validity: editing a node, wire or setting resets
//     it; moving a node does not. After each save the editor asks the backend
//     to check the workflow, and the bottom row lists any problems.
import { create } from 'zustand'
import { addEdge, applyEdgeChanges, applyNodeChanges } from '@xyflow/react'
import { getNodeTypes } from '@/services/nodeTypeService'
import { getRun, getWorkflow, runWorkflow, saveWorkflow, validateWorkflow } from '@/services/workflowService'
import { typeIdFor } from '@/lib/nodeKinds'

const AUTOSAVE_MS = 1500
const RUN_POLL_MS = 1000
const RUN_DONE = ['success', 'failed', 'cancelled', 'timed_out']
let saveTimer = null

// ---- converting between the backend's shape and React Flow's shape -------

function toFlowNode(n) {
  return {
    id: n.node_id,
    type: n.node_type, // picks the drawing: TriggerNode, ActionNode, ...
    position: n.position ?? { x: 0, y: 0 },
    data: {
      node_type: n.node_type,
      provider: n.provider ?? null,
      action_name: n.action_name ?? null,
      connection_id: n.connection_id ?? null,
      config: n.config ?? {},
    },
  }
}

function toApiNode(n) {
  return {
    node_id: n.id,
    node_type: n.data.node_type,
    provider: n.data.provider,
    action_name: n.data.action_name,
    connection_id: n.data.connection_id,
    config: n.data.config,
    position: { x: Math.round(n.position.x), y: Math.round(n.position.y) },
  }
}

const toFlowEdge = (e) => ({ id: e.id, source: e.source, target: e.target, sourceHandle: e.sourceHandle || 'main' })
const toApiEdge = (e) => ({ id: e.id, source: e.source, target: e.target, sourceHandle: e.sourceHandle || 'main' })

const newId = (kind) => `${kind}-${Math.random().toString(36).slice(2, 7)}`

function defaultsFor(definition) {
  const config = {}
  for (const field of definition.fields) if (field.default !== null && field.default !== undefined) config[field.key] = field.default
  return config
}

// ---- the store ------------------------------------------------------------

export const useWorkflowStore = create((set, get) => ({
  catalogue: null, // { list, byId } from GET /api/node-types
  workflow: null, // { workflow_id, title, description, is_valid, is_active, version }
  nodes: [],
  edges: [],
  selectedNodeId: null,
  focusRequest: null, // { id, at } asks the canvas to centre on a node
  saveState: 'saved', // saved | unsaved | saving | error
  message: null, // a plain one-line notice for the user
  validation: null, // { is_valid, problems, node_validity }
  checking: false,
  run: null, // the latest run started from this editor

  async loadCatalogue() {
    if (get().catalogue) return
    const data = await getNodeTypes()
    const byId = Object.fromEntries(data.node_types.map((d) => [d.type_id, d]))
    set({ catalogue: { list: data.node_types, byId } })
  },

  definitionFor(node) {
    return get().catalogue?.byId[typeIdFor(node.data ?? node)] ?? null
  },

  async open(workflowId) {
    clearTimeout(saveTimer)
    set({ workflow: null, nodes: [], edges: [], validation: null, run: null, message: null, selectedNodeId: null })
    const wf = await getWorkflow(workflowId)
    set({
      workflow: {
        workflow_id: wf.workflow_id,
        title: wf.title,
        description: wf.description,
        is_valid: wf.is_valid,
        is_active: wf.is_active,
        version: wf.version,
      },
      nodes: wf.nodes.map(toFlowNode),
      edges: (wf.edges ?? []).map(toFlowEdge),
      saveState: 'saved',
    })
    get().check()
  },

  // React Flow reports drags, selections, deletions and size measurements here.
  onNodesChange(changes) {
    set({ nodes: applyNodeChanges(changes, get().nodes) })
    const select = changes.find((c) => c.type === 'select' && c.selected)
    if (select) set({ selectedNodeId: select.id })
    else if (changes.some((c) => c.type === 'select' && !c.selected && c.id === get().selectedNodeId)) set({ selectedNodeId: null })
    const meaningful = changes.some(
      (c) => c.type === 'remove' || c.type === 'add' || (c.type === 'position' && c.dragging === false),
    )
    if (changes.some((c) => c.type === 'remove' && c.id === get().selectedNodeId)) set({ selectedNodeId: null })
    if (meaningful) get().markChanged()
  },

  onEdgesChange(changes) {
    set({ edges: applyEdgeChanges(changes, get().edges) })
    if (changes.some((c) => c.type === 'remove' || c.type === 'add')) get().markChanged()
  },

  // A wire may not start and end on the same step, and nothing may wire into the trigger.
  isValidConnection(connection) {
    if (connection.source === connection.target) return false
    const target = get().nodes.find((n) => n.id === connection.target)
    return target?.data.node_type !== 'trigger'
  },

  onConnect(connection) {
    if (!get().isValidConnection(connection)) return
    const sourceHandle = connection.sourceHandle || 'main'
    const edge = { ...connection, sourceHandle, id: `${connection.source}-${sourceHandle}-${connection.target}` }
    set({ edges: addEdge(edge, get().edges) })
    get().markChanged()
  },

  // Adds a step from the left bar. Placed at `position`, or below the last step.
  addStep(typeId, position) {
    const definition = get().catalogue?.byId[typeId]
    if (!definition || !definition.available) return
    if (definition.node_type === 'trigger' && get().nodes.some((n) => n.data.node_type === 'trigger')) {
      set({ message: 'An automation has one trigger. Remove the current one first to use a different trigger.' })
      return
    }
    const last = get().nodes.at(-1)
    const node = {
      id: newId(definition.node_type),
      type: definition.node_type,
      position: position ?? (last ? { x: last.position.x + 300, y: last.position.y } : { x: 80, y: 160 }),
      data: {
        node_type: definition.node_type,
        provider: definition.provider ?? null,
        action_name: definition.action_name ?? (definition.node_type === 'trigger' ? 'manual' : null),
        connection_id: null,
        config: defaultsFor(definition),
      },
      selected: true,
    }
    set({ nodes: [...get().nodes.map((n) => ({ ...n, selected: false })), node], selectedNodeId: node.id, message: null })
    get().markChanged()
  },

  // For the right bar's form (Fayzan): replace one node's form values.
  updateNodeConfig(nodeId, config, connectionId) {
    set({
      nodes: get().nodes.map((n) =>
        n.id === nodeId
          ? { ...n, data: { ...n.data, config, connection_id: connectionId === undefined ? n.data.connection_id : connectionId } }
          : n,
      ),
    })
    get().markChanged()
  },

  setTitle(title) {
    set({ workflow: { ...get().workflow, title } })
    get().markChanged()
  },

  selectNode(id) {
    set({ selectedNodeId: id, nodes: get().nodes.map((n) => ({ ...n, selected: n.id === id })) })
  },

  // The bottom row's validation list calls this to jump to a node.
  focusNode(id) {
    get().selectNode(id)
    set({ focusRequest: { id, at: Date.now() } })
  },

  markChanged() {
    set({ saveState: 'unsaved' })
    clearTimeout(saveTimer)
    saveTimer = setTimeout(() => get().save(), AUTOSAVE_MS)
  },

  async save() {
    clearTimeout(saveTimer)
    const { workflow, nodes, edges } = get()
    if (!workflow) return
    set({ saveState: 'saving' })
    try {
      const saved = await saveWorkflow(workflow.workflow_id, {
        title: workflow.title?.trim() || 'Untitled automation',
        description: workflow.description,
        nodes: nodes.map(toApiNode),
        edges: edges.map(toApiEdge),
      })
      // Keep what is on screen (the user may have kept editing); take only the
      // server's flags and version.
      set({
        workflow: { ...get().workflow, is_valid: saved.is_valid, is_active: saved.is_active, version: saved.version },
        saveState: get().saveState === 'saving' ? 'saved' : get().saveState,
      })
      await get().check()
    } catch (err) {
      set({ saveState: 'error', message: err.message })
    }
  },

  async check() {
    const { workflow } = get()
    if (!workflow) return null
    set({ checking: true })
    try {
      const result = await validateWorkflow(workflow.workflow_id)
      set({ validation: result, workflow: { ...get().workflow, is_valid: result.is_valid } })
      return result
    } catch (err) {
      set({ message: err.message })
      return null
    } finally {
      set({ checking: false })
    }
  },

  async startRun() {
    if (get().saveState !== 'saved') await get().save()
    const result = await get().check()
    if (!result) return
    if (!result.is_valid) {
      set({ message: 'Fix the problems listed below, then run again.' })
      return
    }
    try {
      const { log_id } = await runWorkflow(get().workflow.workflow_id)
      set({ run: { log_id, status: 'queued', node_results: [] }, message: null })
      get().followRun(log_id)
    } catch (err) {
      set({ message: err.message })
    }
  },

  // Re-reads the run every second until it finishes (live status comes later).
  async followRun(logId, tries = 0) {
    try {
      const run = await getRun(logId)
      if (get().run?.log_id !== logId) return
      set({ run })
      if (!RUN_DONE.includes(run.status) && tries < 240) {
        setTimeout(() => get().followRun(logId, tries + 1), RUN_POLL_MS)
      }
    } catch {
      setTimeout(() => get().followRun(logId, tries + 1), RUN_POLL_MS * 2)
    }
  },

  dismissMessage() {
    set({ message: null })
  },
}))

// Where the workflow is on the status strip: Draft -> Configured -> Valid -> Ran.
// Manual workflows are run, never "Active" (Baseline 2.3).
export function stageOf({ nodes, validation, run, workflow }) {
  if (run?.status === 'success') return 'ran'
  if (workflow?.is_active) return 'active'
  if (validation?.is_valid) return 'valid'
  const errors = (validation?.problems ?? []).filter((p) => p.level === 'error')
  const unconfigured = errors.some((p) => ['field', 'no_account', 'empty'].includes(p.code))
  if (nodes.length > 0 && validation && !unconfigured) return 'configured'
  return 'draft'
}