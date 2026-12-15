// The little celebration after a successful run: a drop falls onto the
// canvas, splashes, and a card says what happened ("Your drop landed").
// It shows once per run and fades after a few seconds, or on Close.
import { useEffect, useState } from 'react'
import DropletMark from '@/components/brand/DropletMark'
import { useWorkflowStore } from '@/store/workflowStore'

const SHOW_MS = 5000

// "Send a message to a channel and Add a row" from the steps that ran.
function whatHappened(run, nodes, definitionFor) {
  const labels = (run.node_results ?? [])
    .filter((r) => r.status === 'success')
    .map((r) => nodes.find((n) => n.id === r.node_id))
    .filter((n) => n && n.data.node_type !== 'trigger')
    .map((n) => definitionFor(n)?.label)
    .filter(Boolean)
  if (labels.length === 0) return 'every step ran.'
  const list = labels.length === 1 ? labels[0] : `${labels.slice(0, -1).join(', ')} and ${labels.at(-1)}`
  return `${list}, done${run.duration_ms != null ? ` in ${(run.duration_ms / 1000).toFixed(1)} s` : ''}.`
}

// The splash itself: rings spreading out under the drop (SVG animation, no CSS needed).
function Splash() {
  const ring = (delay) => (
    <ellipse cx="60" cy="58" rx="4" ry="1.5" fill="none" stroke="var(--color-accent)" strokeWidth="1.5" opacity="0">
      <animate attributeName="rx" values="4;52" dur="1.4s" begin={delay} fill="freeze" />
      <animate attributeName="ry" values="1.5;14" dur="1.4s" begin={delay} fill="freeze" />
      <animate attributeName="opacity" values="0.8;0" dur="1.4s" begin={delay} fill="freeze" />
    </ellipse>
  )
  return (
    <svg viewBox="0 0 120 72" width="120" height="72" aria-hidden="true">
      {ring('0.35s')}
      {ring('0.6s')}
      {ring('0.85s')}
      <g>
        <animateTransform attributeName="transform" type="translate" values="0,-40;0,0;0,0" keyTimes="0;0.35;1" dur="1s" fill="freeze" />
        <animate attributeName="opacity" values="1;1;0" keyTimes="0;0.4;0.6" dur="1s" fill="freeze" />
        <foreignObject x="48" y="26" width="24" height="30">
          <DropletMark size={24} />
        </foreignObject>
      </g>
    </svg>
  )
}

export default function RunSplash() {
  const run = useWorkflowStore((s) => s.run)
  const nodes = useWorkflowStore((s) => s.nodes)
  const definitionFor = useWorkflowStore((s) => s.definitionFor)
  const [done, setDone] = useState(null) // the run already celebrated
  const showing = run?.status === 'success' && done !== run.log_id

  useEffect(() => {
    if (!showing) return
    const t = setTimeout(() => setDone(run.log_id), SHOW_MS)
    return () => clearTimeout(t)
  }, [showing, run?.log_id])

  if (!showing) return null
  return (
    <div role="status" className="pointer-events-none absolute inset-x-0 top-16 z-20 flex justify-center">
      <div className="pointer-events-auto flex items-center gap-3 rounded-2xl border border-line bg-card py-2 pr-4 pl-2 shadow-lg">
        <Splash />
        <div className="max-w-sm">
          <p className="text-base font-semibold text-ink">Your drop landed!</p>
          <p className="text-sm text-ink-muted">{whatHappened(run, nodes, definitionFor)}</p>
        </div>
        <button type="button" onClick={() => setDone(run.log_id)} className="ml-2 cursor-pointer self-start text-xs text-accent hover:underline">
          Close
        </button>
      </div>
    </div>
  )
}