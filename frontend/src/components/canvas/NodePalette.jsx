// The left bar's "Add a step" list: every step type as plain text, grouped by
// kind (UI direction v1). Click a step to add it, or drag it onto the canvas.
// Steps that aren't built yet show "Coming soon" and can't be added.
import { useWorkflowStore } from '@/store/workflowStore'
import { DRAG_TYPE } from '@/components/canvas/Canvas'

const GROUP_ORDER = ['Start', 'Slack', 'Notion', 'Gmail', 'Google Calendar', 'Google Drive', 'Google Sheets', 'Logic', 'AI']

export default function NodePalette() {
  const catalogue = useWorkflowStore((s) => s.catalogue)
  const addStep = useWorkflowStore((s) => s.addStep)
  const hasTrigger = useWorkflowStore((s) => s.nodes.some((n) => n.data.node_type === 'trigger'))

  if (!catalogue) return <p className="px-4 py-2 text-sm text-ink-muted">Loading steps…</p>

  const groups = {}
  for (const d of catalogue.list) (groups[d.group] ??= []).push(d)
  const rank = (g) => (GROUP_ORDER.includes(g) ? GROUP_ORDER.indexOf(g) : 99)
  const names = Object.keys(groups).sort((a, b) => rank(a) - rank(b))

  return (
    <nav aria-label="Steps you can add" className="space-y-4 px-2 py-2">
      {names.map((group) => (
        <section key={group}>
          <h3 className="px-2 pb-1 font-mono text-xs uppercase tracking-wide text-ink-muted">{group}</h3>
          <ul>
            {groups[group].map((d) => {
              const blocked = !d.available || (d.node_type === 'trigger' && hasTrigger)
              return (
                <li key={d.type_id}>
                  <button
                    type="button"
                    disabled={blocked}
                    draggable={!blocked}
                    onDragStart={(e) => {
                      e.dataTransfer.setData(DRAG_TYPE, d.type_id)
                      e.dataTransfer.effectAllowed = 'move'
                    }}
                    onClick={() => addStep(d.type_id)}
                    title={d.description}
                    className="flex w-full items-center justify-between rounded-sm px-2 py-1 text-left text-sm text-ink hover:bg-card focus-visible:outline-2 focus-visible:outline-accent disabled:cursor-not-allowed disabled:text-ink-muted disabled:hover:bg-transparent"
                  >
                    <span>{d.label}</span>
                    {!d.available && <span className="font-mono text-xs">Coming soon</span>}
                  </button>
                </li>
              )
            })}
          </ul>
        </section>
      ))}
    </nav>
  )
}