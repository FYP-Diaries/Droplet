// The card every step on the canvas is drawn with. The five kind files
// (TriggerNode, ActionNode, ConditionNode, LoopNode, AINode) use it and say
// what is different about their kind: whether wires can come in, which exits
// it has, and one line of detail. The kind shows as the coloured stripe on the
// left edge and a small mono word, not an icon (UI direction v1).
// Wires come in on the left and leave on the right.
import { Handle, Position } from '@xyflow/react'
import { HANDLE_WORDS, KINDS } from '@/lib/nodeKinds'
import { useWorkflowStore } from '@/store/workflowStore'

const HANDLE_CLASS = '!h-3 !w-3 !rounded-sm !border-[1.5px] !border-ink !bg-card'

export default function StepNode({ id, data, selected, hasInput = true, exits, detail }) {
  const definition = useWorkflowStore((s) => s.definitionFor({ data }))
  const hasError = useWorkflowStore((s) => s.validation?.node_validity?.[id] === false)
  const kind = KINDS[data.node_type] ?? KINDS.action
  const handles = exits ?? definition?.output_handles ?? ['main']

  const ring = selected ? 'outline-2 outline-offset-2 outline-accent' : hasError ? 'outline-2 outline-offset-2 outline-error' : ''

  return (
    <div className={`press w-56 border-l-[6px] ${kind.stripe} bg-card px-3 py-2 ${ring}`}>
      {hasInput && <Handle type="target" position={Position.Left} className={HANDLE_CLASS} />}

      <p className="font-mono text-xs uppercase tracking-wide text-ink-muted">{kind.word}</p>
      <p className="text-sm font-semibold text-ink">{definition?.label ?? 'Unknown step'}</p>
      {detail && <p className="truncate text-xs text-ink-muted">{detail}</p>}
      {definition && !definition.available && <p className="mt-1 font-mono text-xs text-ink-muted">Coming soon</p>}
      {hasError && <p className="mt-1 text-xs text-error">Needs attention</p>}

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