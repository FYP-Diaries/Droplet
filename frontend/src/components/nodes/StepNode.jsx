// The card every step on the canvas is drawn with. The five kind files
// (TriggerNode, ActionNode, ConditionNode, LoopNode, AINode) use it and say
// what is different about their kind: whether wires can come in, which exits
// it has, and one line of detail.
// The top line shows the app's logo and name in bold (or the step's icon and
// kind, such as "If / Else"), so you can tell steps apart at a glance. The
// coloured stripe on the left edge also shows the kind.
// Wires come in on the left and leave on the right.
import { Handle, Position } from '@xyflow/react'
import { CircleAlert, CircleDashed } from 'lucide-react'
import AppIcon from '@/components/common/AppIcon'
import { appName } from '@/lib/apps'
import { HANDLE_WORDS, KINDS } from '@/lib/nodeKinds'
import { isSetupProblem } from '@/lib/problems'
import { useWorkflowStore } from '@/store/workflowStore'

const HANDLE_CLASS = '!h-3 !w-3 !rounded-sm !border-[1.5px] !border-ink !bg-card'

export default function StepNode({ id, data, selected, hasInput = true, exits, detail }) {
  const definition = useWorkflowStore((s) => s.definitionFor({ data }))
  const hasError = useWorkflowStore((s) => s.validation?.node_validity?.[id] === false)
  // A step that is only unwired or has empty required fields is "not set up
  // yet", shown calmly. Anything else is a real mistake, shown in red.
  const onlySetup = useWorkflowStore((s) =>
    (s.validation?.problems ?? []).filter((p) => p.node_id === id).every(isSetupProblem),
  )
  const needsSetup = hasError && onlySetup
  const hasMistake = hasError && !onlySetup
  const kind = KINDS[data.node_type] ?? KINDS.action
  const handles = exits ?? definition?.output_handles ?? ['main']

  const heading = appName(data.provider) ?? definition?.group ?? kind.word

  // Selected: a solid accent ring and a lift. Needs attention: a red ring.
  const ring = selected
    ? 'ring-2 ring-accent ring-offset-2 ring-offset-paper shadow-md'
    : hasMistake
      ? 'ring-2 ring-error ring-offset-2 ring-offset-paper'
      : needsSetup
        ? 'outline-2 outline-dashed outline-offset-2 outline-ink-muted/40 shadow-sm hover:shadow-md'
        : 'shadow-sm hover:shadow-md'

  return (
    <div className={`w-60 rounded-lg border border-line border-l-[6px] ${kind.stripe} bg-card px-3 py-2.5 transition-shadow ${ring}`}>
      {hasInput && <Handle type="target" position={Position.Left} className={HANDLE_CLASS} />}

      <div className="flex items-center gap-2">
        <AppIcon provider={data.provider} typeId={definition?.type_id} group={definition?.group} size={14} />
        <span className="text-xs font-bold text-ink">{heading}</span>
      </div>
      <p className="mt-1.5 text-sm font-semibold leading-snug text-ink">{definition?.label ?? 'Unknown step'}</p>
      {detail && <p className="mt-0.5 truncate text-xs text-ink-muted">{detail}</p>}
      {definition && !definition.available && <p className="mt-1 text-xs text-ink-muted">Coming soon</p>}
      {needsSetup && (
        <p className="mt-1.5 flex items-center gap-1 text-xs font-medium text-ink-muted">
          <CircleDashed size={13} aria-hidden="true" />
          Not set up yet
        </p>
      )}
      {hasMistake && (
        <p className="mt-1.5 flex items-center gap-1 text-xs font-medium text-error">
          <CircleAlert size={13} aria-hidden="true" />
          Needs attention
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