// The card every step on the canvas is drawn with. The five kinds in
// kinds.jsx (TriggerNode, ActionNode, ConditionNode, LoopNode, AINode) use it and say
// what is different about their kind: whether wires can come in, which exits
// it has, and one line of detail.
// The top line shows the app's logo and name in bold (or the step's icon and
// kind, such as "If / Else"), so you can tell steps apart at a glance. The
// coloured stripe on the left edge also shows the kind.
// Steps with problems carry a flag in the corner (red: fix, amber: to do)
// whose tooltip lists what to do, and a ring in the same colour.
// Wires come in on the left and leave on the right.
import { useEffect, useRef } from 'react'
import { Handle, Position } from '@xyflow/react'
import { CircleAlert, CircleDashed } from 'lucide-react'
import AppIcon from '@/components/common/AppIcon'
import { appName } from '@/lib/apps'
import { HANDLE_WORDS, KINDS } from '@/lib/nodeKinds'
import { LEVEL_WORDS, worstLevel } from '@/lib/problems'
import { useWorkflowStore } from '@/store/workflowStore'

const HANDLE_CLASS = '!h-3 !w-3 !rounded-sm !border-[1.5px] !border-ink !bg-card'
const EMPTY = []

// The flag in the step's top-right corner: red for a Fix, amber for a To do,
// with how many there are. Hovering shows every message.
function Flag({ problems }) {
  const level = worstLevel(problems)
  if (!level || level === 'warning') return null
  const tone = level === 'error' ? 'bg-error text-white' : 'bg-warning text-white'
  const tip = problems.map((p) => `${LEVEL_WORDS[p.level]}: ${p.message}`).join('\n')
  return (
    <span
      title={tip}
      aria-label={`${problems.length} ${problems.length === 1 ? 'thing' : 'things'} to sort out. ${tip}`}
      className={`absolute -top-2.5 -right-2.5 flex h-6 min-w-6 cursor-help items-center justify-center gap-0.5 rounded-full px-1.5 text-xs font-bold shadow-sm ${tone}`}
    >
      {problems.length}
    </span>
  )
}

export default function StepNode({ id, data, selected, hasInput = true, exits, detail }) {
  const definition = useWorkflowStore((s) => s.definitionFor({ data }))
  const problems = useWorkflowStore((s) => s.validation?.problems) ?? EMPTY
  const mine = problems.filter((p) => p.node_id === id)
  const level = worstLevel(mine)
  // "To do": not finished yet (calm). "Fix": a real mistake (red).
  const needsSetup = level === 'todo'
  const hasMistake = level === 'error'
  const kind = KINDS[data.node_type] ?? KINDS.action
  const handles = exits ?? definition?.output_handles ?? ['main']
  const heading = appName(data.provider) ?? definition?.group ?? kind.word

  // "Show me" makes the step glow for a moment.
  const pulse = useWorkflowStore((s) => (s.pulse?.id === id ? s.pulse.at : null))
  const card = useRef(null)
  useEffect(() => {
    if (!pulse || !card.current?.animate) return
    const glow = 'color-mix(in srgb, var(--color-accent) 35%, transparent)'
    card.current.animate(
      [{ boxShadow: `0 0 0 0 ${glow}` }, { boxShadow: `0 0 0 14px transparent` }],
      { duration: 800, iterations: 2, easing: 'ease-out' },
    )
  }, [pulse])

  // Selected: the accent ring. A mistake: a red ring. Not set up yet: a soft dashed outline.
  const ring = selected
    ? 'ring-2 ring-accent ring-offset-2 ring-offset-paper shadow-md'
    : hasMistake
      ? 'ring-2 ring-error ring-offset-2 ring-offset-paper'
      : needsSetup
        ? 'outline-2 outline-dashed outline-offset-2 outline-warning/50 shadow-sm hover:shadow-md'
        : 'shadow-sm hover:shadow-md'

  return (
    <div
      ref={card}
      className={`relative w-60 rounded-lg border border-line border-l-[6px] ${kind.stripe} bg-card px-3 py-2.5 transition-shadow ${ring}`}
    >
      {hasInput && <Handle type="target" position={Position.Left} className={HANDLE_CLASS} />}
      <Flag problems={mine} />

      <div className="flex items-center gap-2">
        <AppIcon provider={data.provider} typeId={definition?.type_id} group={definition?.group} size={14} />
        <span className="text-xs font-bold text-ink">{heading}</span>
      </div>
      <p className="mt-1.5 text-sm font-semibold leading-snug text-ink">{definition?.label ?? 'Unknown step'}</p>
      {detail && <p className="mt-0.5 truncate text-xs text-ink-muted">{detail}</p>}
      {definition && !definition.available && <p className="mt-1 text-xs text-ink-muted">Coming soon</p>}
      {needsSetup && (
        <p className="mt-1.5 flex items-center gap-1 text-xs font-medium text-warning">
          <CircleDashed size={13} aria-hidden="true" />
          Not set up yet: {mine.length === 1 ? '1 thing' : `${mine.length} things`} to do
        </p>
      )}
      {hasMistake && (
        <p className="mt-1.5 flex items-center gap-1 text-xs font-medium text-error">
          <CircleAlert size={13} aria-hidden="true" />
          Needs fixing: hover the red flag
        </p>
      )}

      {handles.map((handle, i) => (
        <div key={handle}>
          <Handle
            type="source"
            id={handle}
            position={Position.Right}
            className={HANDLE_CLASS}
            style={{ top: handles.length === 1 ? '50%' : `${30 + i * 40}%` }}
          />
          {HANDLE_WORDS[handle] && (
            <span
              className="absolute left-[calc(100%+0.75rem)] whitespace-nowrap font-mono text-xs text-ink-muted"
              style={{ top: `calc(${30 + i * 40}% - 0.5rem)` }}
            >
              {HANDLE_WORDS[handle]}
            </span>
          )}
        </div>
      ))}
    </div>
  )
}