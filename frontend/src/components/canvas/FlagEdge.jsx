// A wire with a problem, drawn red with a small "!" in the middle. Hovering
// the "!" says what is wrong and how to fix it. Ordinary wires use React
// Flow's default drawing; only flagged ones use this.
import { BaseEdge, EdgeLabelRenderer, getBezierPath } from '@xyflow/react'

export default function FlagEdge({ id, sourceX, sourceY, targetX, targetY, sourcePosition, targetPosition, markerEnd, data, selected }) {
  const [path, labelX, labelY] = getBezierPath({ sourceX, sourceY, targetX, targetY, sourcePosition, targetPosition })
  return (
    <>
      <BaseEdge
        id={id}
        path={path}
        markerEnd={markerEnd}
        style={{ stroke: 'var(--color-error)', strokeWidth: selected ? 3 : 2, strokeDasharray: '6 4' }}
      />
      <EdgeLabelRenderer>
        <span
          title={data?.problem}
          aria-label={data?.problem}
          className="nodrag nopan pointer-events-auto absolute flex h-5 w-5 cursor-help items-center justify-center rounded-full bg-error text-xs font-bold text-white shadow-sm"
          style={{ transform: `translate(-50%, -50%) translate(${labelX}px, ${labelY}px)` }}
        >
          !
        </span>
      </EdgeLabelRenderer>
    </>
  )
}