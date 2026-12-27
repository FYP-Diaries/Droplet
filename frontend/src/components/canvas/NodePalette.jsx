// The "Add a step" tab in the editor's left panel. Every step you can use is a
// small card with its app logo (or icon) and a bold name, grouped by app.
// Drag a card onto the canvas, or click it to add it next to the last step.
// Steps that aren't built yet sit together in one folded "Coming soon" group
// at the bottom, so they don't get in the way. The search box filters both.
import { useState } from 'react'
import { GripVertical, Search } from 'lucide-react'
import AppIcon from '@/components/common/AppIcon'
import { useWorkflowStore } from '@/store/workflowStore'
import { DRAG_TYPE } from '@/components/canvas/Canvas'

const GROUP_ORDER = ['Start', 'Slack', 'Discord', 'Microsoft Teams', 'Notion', 'Gmail', 'Google Calendar', 'Google Drive', 'Google Sheets', 'Logic', 'AI']
const rank = (g) => (GROUP_ORDER.includes(g) ? GROUP_ORDER.indexOf(g) : 99)

// [["Slack", [step, step]], ["Logic", [step]]], in the order above.
function byGroup(steps) {
  const groups = {}
  for (const d of steps) (groups[d.group] ??= []).push(d)
  return Object.entries(groups).sort(([a], [b]) => rank(a) - rank(b))
}

function GroupHeading({ group }) {
  return (
    <h3 className="flex items-center gap-2 px-1 pb-1.5 text-sm font-bold text-ink">
      <AppIcon group={group} size={14} />
      {group}
    </h3>
  )
}

function StepCard({ step, blockedReason, onAdd }) {
  const blocked = Boolean(blockedReason)
  return (
    <li>
      <button
        type="button"
        disabled={blocked}
        draggable={!blocked}
        onDragStart={(e) => {
          e.dataTransfer.setData(DRAG_TYPE, step.type_id)
          e.dataTransfer.effectAllowed = 'move'
        }}
        onClick={() => onAdd(step.type_id)}
        title={blocked ? blockedReason : 'Drag onto the canvas, or click to add'}
        className="group flex w-full cursor-grab items-center gap-2.5 rounded-lg border border-line bg-card px-2.5 py-2 text-left shadow-xs transition hover:-translate-y-px hover:border-accent hover:shadow-sm focus-visible:outline-2 focus-visible:outline-accent active:cursor-grabbing disabled:translate-y-0 disabled:cursor-not-allowed disabled:opacity-55 disabled:shadow-none disabled:hover:border-line"
      >
        <AppIcon provider={step.provider} typeId={step.type_id} group={step.group} size={16} />
        <span className="min-w-0 flex-1">
          <span className="block text-sm font-semibold leading-snug text-ink">{step.label}</span>
          {blocked && <span className="block text-xs text-ink-muted">{blockedReason}</span>}
        </span>
        {!blocked && (
          <GripVertical size={16} aria-hidden="true" className="shrink-0 text-ink-muted opacity-40 group-hover:opacity-100" />
        )}
      </button>
    </li>
  )
}

export default function NodePalette() {
  const catalogue = useWorkflowStore((s) => s.catalogue)
  const addStep = useWorkflowStore((s) => s.addStep)
  const hasTrigger = useWorkflowStore((s) => s.nodes.some((n) => n.data.node_type === 'trigger'))
  const [query, setQuery] = useState('')

  if (!catalogue) return <p className="px-4 py-3 text-sm text-ink-muted">Loading steps…</p>

  const q = query.trim().toLowerCase()
  const matches = (d) => !q || [d.label, d.group, d.description].some((t) => t?.toLowerCase().includes(q))
  const steps = catalogue.list.filter(matches)
  const ready = byGroup(steps.filter((d) => d.available))
  const later = byGroup(steps.filter((d) => !d.available))
  const laterCount = later.reduce((n, [, list]) => n + list.length, 0)

  return (
    <div className="space-y-4 px-3 py-3">
      <label className="relative block">
        <span className="sr-only">Search steps</span>
        <Search size={15} aria-hidden="true" className="pointer-events-none absolute top-1/2 left-2.5 -translate-y-1/2 text-ink-muted" />
        <input
          type="search"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Search steps"
          className="w-full rounded-lg border border-line bg-card py-1.5 pr-2.5 pl-8 text-sm text-ink placeholder:text-ink-muted focus-visible:outline-2 focus-visible:outline-accent"
        />
      </label>

      {!q && <p className="px-1 text-xs text-ink-muted">Drag a step onto the canvas, or click it to add.</p>}

      {ready.length === 0 && laterCount === 0 && <p className="px-1 text-sm text-ink-muted">No steps match “{query}”.</p>}

      {ready.map(([group, list]) => (
        <section key={group}>
          <GroupHeading group={group} />
          <ul className="space-y-1.5">
            {list.map((d) => (
              <StepCard
                key={d.type_id}
                step={d}
                onAdd={addStep}
                blockedReason={d.node_type === 'trigger' && hasTrigger ? 'A workflow has one start step' : null}
              />
            ))}
          </ul>
        </section>
      ))}

      {laterCount > 0 && (
        // Opens by itself while you search, so matches aren't hidden.
        <details key={q ? 'searching' : 'idle'} open={Boolean(q)} className="rounded-lg border border-dashed border-line px-2.5 py-2">
          <summary className="cursor-pointer text-sm font-semibold text-ink-muted hover:text-ink">Coming soon ({laterCount})</summary>
          <div className="mt-2 space-y-3">
            {later.map(([group, list]) => (
              <section key={group}>
                <p className="flex items-center gap-2 pb-1 text-xs font-bold text-ink-muted">
                  <AppIcon group={group} size={12} muted />
                  {group}
                </p>
                <ul className="space-y-0.5 pl-7">
                  {list.map((d) => (
                    <li key={d.type_id} title={d.description} className="text-xs text-ink-muted">
                      {d.label}
                    </li>
                  ))}
                </ul>
              </section>
            ))}
          </div>
        </details>
      )}
    </div>
  )
}