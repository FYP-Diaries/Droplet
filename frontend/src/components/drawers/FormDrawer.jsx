// The right bar's form for the selected step (UI direction v1, Step 3; Module II).
//
// How it works:
//   1. It reads the selected step from the editor store (Ifra's Zustand store),
//      finds that step's definition in the node catalogue, and draws one
//      ConfigField per field. No form is hard-coded.
//   2. Every change goes straight into the store with updateNodeConfig, so the
//      canvas auto-save picks it up. There is no Save button in the form.
//   3. After each change (a short pause, so it doesn't fire on every key) the
//      values are checked by the backend, with the same rules the workflow
//      check uses. Messages show under a field once the user has left it,
//      and the header always says how many settings still need attention.
//   4. Close deselects the step. Delete step asks to confirm inline (no pop-up),
//      then removes the step and its wires.
//   6. The top of the form lists the step's problems from the workflow check
//      (Ifra's validation, via the store) in plain sentences: "Fix" in red for
//      real mistakes, "To do" in amber for setup that isn't finished, "Note" in grey.
//      Each field's own message shows under it once the user has left the field.
//   5. The header shows the app's logo (or the step's icon) and the step's name,
//      and the fields are grouped under plain headings: Account, Settings and
//      "If it fails" (UI direction v2, Fayzan item 5).
import { useEffect, useMemo, useRef, useState } from 'react'
import AppIcon from '@/components/common/AppIcon'
import { Button, StatusLabel } from '@/components/ui'
import ConfigField from '@/components/drawers/ConfigFields'
import { KINDS } from '@/lib/nodeKinds'
import { availableResults, upstreamForCheck } from '@/lib/upstream'
import { getNodeTypes, validateNodeConfig } from '@/services/nodeTypeService'
import { listApps } from '@/services/optionsService'
import { useWorkflowStore } from '@/store/workflowStore'

// Should this field show, given the other values? (the definition's show_if)
function isVisible(field, config, fields) {
  if (!field.show_if) return true
  let current = config[field.show_if.field]
  if (current === undefined) current = fields.find((f) => f.key === field.show_if.field)?.default
  return field.show_if.equals.includes(current)
}

const CHECK_DELAY_MS = 300

// Field groups in the form, by field key. Anything not listed is a setting.
const FAILURE_KEYS = new Set(['retry_enabled', 'retry_times', 'retry_wait', 'on_failure'])
const GROUPS = [
  ['account', 'Account'],
  ['settings', 'Settings'],
  ['failure', 'If it fails'],
]
function groupOf(field) {
  if (field.key === 'connection_id') return 'account'
  if (FAILURE_KEYS.has(field.key)) return 'failure'
  return 'settings'
}

// Operators for the If / Else rules come with the catalogue; fetched once.
function useOperators() {
  const [operators, setOperators] = useState(null)
  useEffect(() => {
    getNodeTypes()
      .then((data) => setOperators({ ...data.condition_operators, without_value: data.operators_without_value }))
      .catch(() => setOperators({}))
  }, [])
  return operators
}

// Every app with the user's accounts ({ slack: { ready, accounts, ... } });
// null while loading, 'error' if it couldn't be loaded.
function useApps() {
  const [apps, setApps] = useState(null)
  useEffect(() => {
    listApps()
      .then((list) => setApps(Object.fromEntries(list.map((a) => [a.id ?? a.provider, a]))))
      .catch(() => setApps('error'))
  }, [])
  return apps
}

function DeleteStep({ onDelete }) {
  const [confirming, setConfirming] = useState(false)
  if (!confirming) {
    return (
      <button type="button" onClick={() => setConfirming(true)} className="cursor-pointer text-sm text-error underline-offset-4 hover:underline">
        Delete step
      </button>
    )
  }
  return (
    <div role="alert" className="space-y-2 rounded-md border border-error/30 bg-error-tint p-3 text-sm text-error">
      <p>Delete this step and its wires? This can't be undone.</p>
      <div className="flex gap-3">
        <button type="button" onClick={onDelete} className="cursor-pointer rounded-md bg-error px-3 py-1 font-semibold text-white hover:opacity-90">
          Delete
        </button>
        <button type="button" onClick={() => setConfirming(false)} className="cursor-pointer px-1 font-semibold text-ink hover:underline">
          Keep it
        </button>
      </div>
    </div>
  )
}

// The step's problems from the last workflow check (Ifra's validation, via the
// store): { level: "todo" | "error" | "warning", message, node_id, field }.
// The messages are already plain sentences that say what to do.
const LEVELS = [
  ['error', 'Fix', 'bg-error-tint', 'bg-error'],
  ['todo', 'To do', 'bg-warning-tint', 'bg-warning'],
  ['warning', 'Note', 'bg-paper', 'bg-ink-muted'],
]

function StepProblems({ nodeId }) {
  const all = useWorkflowStore((s) => s.validation?.problems)
  const mine = (all ?? []).filter((p) => p.node_id === nodeId)
  if (mine.length === 0) return null
  return (
    <ul className="space-y-1.5" aria-label="What this step still needs">
      {LEVELS.flatMap(([level, word, tint, pill]) =>
        mine
          .filter((p) => (p.level ?? 'error') === level)
          .map((p, i) => (
            <li key={`${level}-${p.code}-${p.field ?? ''}-${i}`} className={`flex items-start gap-2 rounded-md px-3 py-2 text-sm text-ink ${tint}`}>
              <span className={`mt-0.5 shrink-0 rounded-full px-2 py-px text-[11px] font-semibold text-white ${pill}`}>{word}</span>
              <span>{p.message}</span>
            </li>
          )),
      )}
    </ul>
  )
}

function StepForm({ node, definition }) {
  const nodes = useWorkflowStore((s) => s.nodes)
  const edges = useWorkflowStore((s) => s.edges)
  const definitionFor = useWorkflowStore((s) => s.definitionFor)
  const updateNodeConfig = useWorkflowStore((s) => s.updateNodeConfig)
  const operators = useOperators()
  const apps = useApps()

  const [config, setConfig] = useState(() => node.data.config ?? {})
  const [touched, setTouched] = useState(() => new Set())
  const [errors, setErrors] = useState({})
  const [checking, setChecking] = useState(false)
  const timer = useRef(null)

  const results = useMemo(() => availableResults(node.id, nodes, edges, definitionFor), [node.id, nodes, edges, definitionFor])
  const upstreamKey = JSON.stringify(upstreamForCheck(results))

  // Check the values with the backend after a short pause.
  useEffect(() => {
    clearTimeout(timer.current)
    let live = true
    timer.current = setTimeout(() => {
      setChecking(true)
      validateNodeConfig(definition.type_id, config, JSON.parse(upstreamKey))
        .then((res) => live && setErrors(res.errors))
        .catch(() => live && setErrors({}))
        .finally(() => live && setChecking(false))
    }, CHECK_DELAY_MS)
    return () => {
      live = false
      clearTimeout(timer.current)
    }
  }, [config, upstreamKey, definition.type_id])

  function change(key, value) {
    const next = { ...config, [key]: value }
    setConfig(next)
    updateNodeConfig(node.id, next)
  }
  // A field is checked when the user leaves it. After that its message follows
  // every change, so it clears the moment the value is fixed.
  const leave = (key) => setTouched((t) => (t.has(key) ? t : new Set(t).add(key)))

  const visible = definition.fields.filter((f) => isVisible(f, config, definition.fields))
  const problemKeys = Object.keys(errors).filter((k) => visible.some((f) => f.key === k))
  const openProblems = problemKeys.length
  // An empty setting is something "to fill in" (a to do), not a mistake "to fix".
  const isBlank = (v) => v === undefined || v === null || v === '' || (Array.isArray(v) && v.length === 0)
  const toFill = problemKeys.filter((k) => isBlank(config[k])).length
  const toFix = openProblems - toFill
  const countWords = [
    toFill && (toFill === 1 ? '1 setting to fill in' : `${toFill} settings to fill in`),
    toFix && (toFix === 1 ? '1 setting to fix' : `${toFix} settings to fix`),
  ]
    .filter(Boolean)
    .join(' · ')
  const appLabel = definition.group

  return (
    <form className="fade-in space-y-6" onSubmit={(e) => e.preventDefault()} noValidate>
      <div className="flex items-center gap-2" aria-live="polite">
        {openProblems === 0 ? (
          <StatusLabel status="configured">Ready</StatusLabel>
        ) : (
          <StatusLabel tone={toFix ? 'error' : 'warning'}>{countWords}</StatusLabel>
        )}
        {checking && <span className="font-mono text-xs text-ink-muted">Checking…</span>}
      </div>

      <StepProblems nodeId={node.id} />

      {visible.length === 0 && <p className="text-sm text-ink-muted">This step has no settings. It is ready to use.</p>}

      {GROUPS.map(([group, heading]) => {
        const fields = visible.filter((f) => groupOf(f) === group)
        if (fields.length === 0) return null
        return (
          <fieldset key={group} className="space-y-4">
            <legend className="mb-3 w-full border-b border-line pb-1 text-sm font-semibold text-ink">{heading}</legend>
            {fields.map((field) => (
              <div key={field.key} onBlur={() => leave(field.key)}>
              <ConfigField
                field={field}
                value={field.key === 'connection_id' ? node.data.connection_id : (config[field.key] ?? (field.default ?? undefined))}
                error={touched.has(field.key) ? errors[field.key] : undefined}
                onChange={(v) => (field.key === 'connection_id' ? updateNodeConfig(node.id, config, v || null) : change(field.key, v))}
                results={results}
                connectionId={node.data.connection_id}
                app={apps === null || apps === 'error' ? apps : apps[definition.provider]}
                appLabel={appLabel}
                operators={operators}
              />
              </div>
            ))}
          </fieldset>
        )
      })}

      {openProblems > 0 && touched.size === 0 && (
        <p className="text-xs text-ink-muted">Fill in the settings above. Each one shows what it needs as you go.</p>
      )}
    </form>
  )
}

export default function FormDrawer() {
  const node = useWorkflowStore((s) => s.nodes.find((n) => n.id === s.selectedNodeId))
  const definition = useWorkflowStore((s) => (node ? s.definitionFor(node) : null))
  const selectNode = useWorkflowStore((s) => s.selectNode)
  const onNodesChange = useWorkflowStore((s) => s.onNodesChange)
  const onEdgesChange = useWorkflowStore((s) => s.onEdgesChange)
  const edges = useWorkflowStore((s) => s.edges)

  if (!node) {
    return (
      <div className="space-y-2 p-4">
        <p className="text-sm text-ink">No step selected.</p>
        <p className="text-sm text-ink-muted">Click a step on the canvas to see and change its settings here.</p>
      </div>
    )
  }

  function deleteStep() {
    const wires = edges.filter((e) => e.source === node.id || e.target === node.id).map((e) => ({ type: 'remove', id: e.id }))
    if (wires.length) onEdgesChange(wires)
    onNodesChange([{ type: 'remove', id: node.id }])
    selectNode(null)
  }

  const kind = KINDS[node.data.node_type] ?? KINDS.action

  return (
    <div className="flex h-full flex-col">
      <div className={`space-y-2 border-b border-line border-l-[6px] ${kind.stripe} px-4 py-3`}>
        <div className="flex items-start justify-between gap-2">
          <div className="flex min-w-0 items-center gap-3">
            <AppIcon provider={definition?.provider} typeId={definition?.type_id} size={20} />
            <div className="min-w-0">
              <p className="text-xs text-ink-muted">
                {definition?.provider ? <span className="font-semibold text-ink">{definition.group}</span> : kind.word}
                {definition?.provider ? ` · ${kind.word}` : ''}
              </p>
              <h3 className="text-lg leading-snug font-semibold text-ink">{definition?.label ?? 'Unknown step'}</h3>
            </div>
          </div>
          <Button variant="link" onClick={() => selectNode(null)} aria-label="Close the settings">
            Close
          </Button>
        </div>
        {definition?.description && <p className="text-sm text-ink-muted">{definition.description}</p>}
      </div>

      <div className="min-h-0 flex-1 overflow-y-auto p-4">
        {!definition && <p className="text-sm text-error">Droplet doesn't recognise this step. Delete it and add it again from the left bar.</p>}
        {definition && !definition.available && (
          <p className="text-sm text-ink-muted">This step is coming soon. It can't be set up or run yet.</p>
        )}
        {definition?.available && <StepForm key={node.id} node={node} definition={definition} />}
      </div>

      <div className="border-t border-line p-4">
        <DeleteStep key={node.id} onDelete={deleteStep} />
      </div>
    </div>
  )
}