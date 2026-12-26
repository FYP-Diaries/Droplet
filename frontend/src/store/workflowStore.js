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
//
// Undo and redo keep up to 50 snapshots of the steps and wires. Each change
// that matters (add, delete, move, wire, settings) records one; typing in a
// setting counts as one change per pause, not one per key.
import { create } from 'zustand'
import { addEdge, applyEdgeChanges, applyNodeChanges } from '@xyflow/react'
import { getNodeTypes } from '@/services/nodeTypeService'
import {
  activateWorkflow,
  deactivateWorkflow,
  getRun,
  getWorkflow,
  runWorkflow,
  saveWorkflow,
  validateWorkflow,
} from '@/services/workflowService'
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

const HISTORY_LIMIT = 50
const MAX_STEPS = 7 // the backend's MAX_NODES_PER_WORKFLOW
const PREFS_KEY = 'droplet.canvasPrefs'
const DEFAULT_PREFS = { grid: 'dots', snap: true, minimap: false } // grid: dots | lines | off

function loadPrefs() {
  try {
    return { ...DEFAULT_PREFS, ...JSON.parse(localStorage.getItem(PREFS_KEY) ?? '{}') }
  } catch {
    return DEFAULT_PREFS
  }
}

// What undo and redo restore: the steps (unselected) and the wires.
const snapshotOf = ({ nodes, edges }) => ({
  nodes: nodes.map(({ selected, dragging, ...n }) => n), // eslint-disable-line no-unused-vars
  edges: edges.map(({ selected, ...e }) => e), // eslint-disable-line no-unused-vars
})

// Left-to-right layout for "Tidy up": each step goes one column right of the
// step before it; Yes branches sit above No branches.
function tidyPositions(nodes, edges) {
  const trigger = nodes.find((n) => n.data.node_type === 'trigger')
  const column = new Map()
  const rowKey = new Map() // for ordering inside a column
  const queue = trigger ? [trigger.id] : []
  if (trigger) {
    column.set(trigger.id, 0)
    rowKey.set(trigger.id, 0)
  }
  while (queue.length) {
    const id = queue.shift()
    const out = edges.filter((e) => e.source === id)
    out.forEach((e, i) => {
      const depth = column.get(id) + 1
      if (column.has(e.target) && column.get(e.target) >= depth) return
      if (depth > nodes.length) return // a circle; stop
      column.set(e.target, depth)
      const branch = { true: -1, each: -1, false: 1, done: 1 }[e.sourceHandle] ?? 0
      rowKey.set(e.target, rowKey.get(id) * 10 + branch + i * 0.1)
      queue.push(e.target)
    })
  }
  const lastColumn = Math.max(0, ...column.values()) + 1
  nodes.forEach((n, i) => {
    if (!column.has(n.id)) {
      column.set(n.id, lastColumn)
      rowKey.set(n.id, i)
    }
  })
  const columns = new Map()
  for (const n of nodes) {
    const c = column.get(n.id)
    if (!columns.has(c)) columns.set(c, [])
    columns.get(c).push(n.id)
  }
  const positions = {}
  for (const [c, ids] of columns) {
    ids.sort((a, b) => rowKey.get(a) - rowKey.get(b))
    ids.forEach((id, i) => {
      positions[id] = { x: 80 + c * 320, y: 200 + (i - (ids.length - 1) / 2) * 170 }
    })
  }
  return positions
}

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
  schedule: null, // after Activate: { next_run_at, summary }
  activating: false,
  nodes: [],
  edges: [],
  selectedNodeId: null,
  focusRequest: null, // { id, at } asks the canvas to centre on a node
  saveState: 'saved', // saved | unsaved | saving | error
  message: null, // a plain one-line notice for the user
  validation: null, // { is_valid, problems, node_validity }
  checking: false,
  run: null, // the latest run started from this editor
  pulse: null, // { id, at }: a step to make glow briefly ("Show me")
  prefs: loadPrefs(), // canvas grid, snap and minimap, remembered in this browser
  history: { past: [], future: [], last: null, lastAt: 0, lastKind: null },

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
    set({ history: { past: [], future: [], last: snapshotOf(get()), lastAt: 0, lastKind: null } })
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
      set({ message: 'A workflow has only one start step. Delete the current one first to use a different one.' })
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
    get().markChanged({ kind: `config:${nodeId}` })
  },

  setTitle(title) {
    set({ workflow: { ...get().workflow, title } })
    get().markChanged({ history: false })
  },

  selectNode(id) {
    set({ selectedNodeId: id, nodes: get().nodes.map((n) => ({ ...n, selected: n.id === id })) })
  },

  // The bottom row's validation list calls this to jump to a node.
  focusNode(id) {
    get().selectNode(id)
    set({ focusRequest: { id, at: Date.now() } })
  },

  // "Show me": centre the step, make it glow for a moment, and open its settings.
  showMe(id) {
    get().focusNode(id)
    set({ pulse: { id, at: Date.now() } })
  },

  // ---- canvas options ----------------------------------------------------

  setPref(key, value) {
    const prefs = { ...get().prefs, [key]: value }
    localStorage.setItem(PREFS_KEY, JSON.stringify(prefs))
    set({ prefs })
  },

  // Right-click "Duplicate": a copy of the step, a little below and to the right.
  duplicateNode(id) {
    const node = get().nodes.find((n) => n.id === id)
    if (!node) return
    if (node.data.node_type === 'trigger') {
      set({ message: 'A workflow has only one start step, so it can\'t be duplicated.' })
      return
    }
    if (get().nodes.length >= MAX_STEPS) {
      set({ message: `A workflow can have up to ${MAX_STEPS} steps. Delete one to make room for a copy.` })
      return
    }
    const copy = {
      ...node,
      id: newId(node.data.node_type),
      position: { x: node.position.x + 40, y: node.position.y + 120 },
      data: { ...node.data, config: structuredClone(node.data.config ?? {}) },
      selected: true,
    }
    set({ nodes: [...get().nodes.map((n) => ({ ...n, selected: false })), copy], selectedNodeId: copy.id, message: null })
    get().markChanged()
  },

  // Right-click "Delete": the step and every wire touching it.
  deleteNode(id) {
    set({
      nodes: get().nodes.filter((n) => n.id !== id),
      edges: get().edges.filter((e) => e.source !== id && e.target !== id),
      selectedNodeId: get().selectedNodeId === id ? null : get().selectedNodeId,
    })
    get().markChanged()
  },

  // "Tidy up": lay the steps out left to right in the order they run.
  tidyUp() {
    const positions = tidyPositions(get().nodes, get().edges)
    set({ nodes: get().nodes.map((n) => ({ ...n, position: positions[n.id] ?? n.position })) })
    get().markChanged()
  },

  // ---- undo and redo -----------------------------------------------------

  // Called after every change. Records the state before it, so undo can go back.
  // Changes of the same kind within a moment (typing, a delete that also
  // removes wires) are one step.
  record(kind = 'edit') {
    const h = get().history
    const now = Date.now()
    const current = snapshotOf(get())
    const sameBurst = now - h.lastAt < 150 || (kind.startsWith('config:') && kind === h.lastKind && now - h.lastAt < 1200)
    const past = sameBurst || !h.last ? h.past : [...h.past, h.last].slice(-HISTORY_LIMIT)
    set({ history: { past, future: [], last: current, lastAt: now, lastKind: kind } })
  },

  undo() {
    const h = get().history
    if (!h.past.length) return
    const previous = h.past.at(-1)
    set({
      nodes: previous.nodes,
      edges: previous.edges,
      selectedNodeId: null,
      history: { past: h.past.slice(0, -1), future: [snapshotOf(get()), ...h.future], last: previous, lastAt: 0, lastKind: null },
    })
    get().markChanged({ history: false })
  },

  redo() {
    const h = get().history
    if (!h.future.length) return
    const next = h.future[0]
    set({
      nodes: next.nodes,
      edges: next.edges,
      selectedNodeId: null,
      history: { past: [...h.past, snapshotOf(get())].slice(-HISTORY_LIMIT), future: h.future.slice(1), last: next, lastAt: 0, lastKind: null },
    })
    get().markChanged({ history: false })
  },

  markChanged({ history = true, kind } = {}) {
    if (history) get().record(kind)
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
      set({ message: 'This workflow isn\'t ready yet. Follow the Next step below, then press Run again.' })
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

  // Activate / Deactivate (DFR-012/013): only for workflows that start by
  // themselves. The backend checks the workflow and the 3-schedule limit.
  async toggleActive() {
    const wf = get().workflow
    if (!wf) return
    set({ activating: true })
    try {
      if (wf.is_active) {
        await deactivateWorkflow(wf.workflow_id)
        set({ workflow: { ...get().workflow, is_active: false }, schedule: null, message: null })
      } else {
        if (get().saveState !== 'saved') await get().save()
        const result = await get().check()
        if (!result?.is_valid) {
          set({ message: 'This workflow isn\'t ready yet. Follow the Next step below, then switch it on.' })
          return
        }
        const on = await activateWorkflow(wf.workflow_id)
        set({ workflow: { ...get().workflow, is_active: true }, schedule: on, message: null })
      }
    } catch (err) {
      set({ message: err.message })
    } finally {
      set({ activating: false })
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
  const blocking = (validation?.problems ?? []).filter((p) => p.level === 'error' || p.level === 'todo')
  const unconfigured = blocking.some((p) => ['field', 'no_account', 'empty'].includes(p.code))
  if (nodes.length > 0 && validation && !unconfigured) return 'configured'
  return 'draft'
}