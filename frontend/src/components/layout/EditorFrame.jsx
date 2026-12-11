// The Figma-style editor frame (UI direction v1, Step 1c).
//
//   +---------+----------------------+-----------+
//   | Files   |       canvas         | Settings  |
//   | (left)  |      (centre)        |  (right)  |
//   +---------+----------------------+-----------+
//   |                Status (bottom)             |
//   +--------------------------------------------+
//
// Left, right and bottom each collapse to a thin labelled strip, and the canvas
// grows to fill the space. Which panels are open is remembered in this browser.
// Callers pass what goes inside: <EditorFrame left={...} center={...} right={...} bottom={...} />
import { useEffect, useId, useState } from 'react'

const STORAGE_KEY = 'droplet.editorFrame'
const DEFAULT_OPEN = { left: true, right: true, bottom: true }

function useOpenPanels() {
  const [open, setOpen] = useState(() => {
    try {
      return { ...DEFAULT_OPEN, ...JSON.parse(localStorage.getItem(STORAGE_KEY) ?? '{}') }
    } catch {
      return DEFAULT_OPEN
    }
  })
  useEffect(() => {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(open))
  }, [open])
  const toggle = (side) => setOpen((o) => ({ ...o, [side]: !o[side] }))
  return [open, toggle]
}

function PanelHeader({ title, controlsId, onCollapse, extra }) {
  return (
    <div className="flex h-10 shrink-0 items-center justify-between border-b border-line px-4">
      <h2 className="font-mono text-xs font-semibold uppercase tracking-wide text-ink">{title}</h2>
      <div className="flex items-center gap-3">
        {extra}
        <button
          type="button"
          onClick={onCollapse}
          aria-expanded="true"
          aria-controls={controlsId}
          className="cursor-pointer rounded-sm font-mono text-xs text-ink-muted hover:text-accent"
        >
          Hide
        </button>
      </div>
    </div>
  )
}

// A collapsed side bar: a narrow strip whose label reads top to bottom.
function CollapsedSide({ title, controlsId, onExpand, side }) {
  return (
    <button
      type="button"
      onClick={onExpand}
      aria-expanded="false"
      aria-controls={controlsId}
      aria-label={`Show ${title}`}
      className={`flex w-9 shrink-0 cursor-pointer items-start justify-center bg-mist pt-4 hover:bg-card ${
        side === 'left' ? 'border-r' : 'border-l'
      } border-line`}
    >
      <span className="font-mono text-xs font-semibold uppercase tracking-wide text-ink [writing-mode:vertical-rl]">{title}</span>
    </button>
  )
}

export default function EditorFrame({ left, center, right, bottom, bottomExtra }) {
  const [open, toggle] = useOpenPanels()
  const ids = { left: useId(), right: useId(), bottom: useId() }

  return (
    <div className="flex h-full flex-col">
      <div className="flex min-h-0 flex-1">
        {open.left ? (
          <aside id={ids.left} aria-label="Files" className="flex w-64 shrink-0 flex-col border-r border-line bg-mist">
            <PanelHeader title="Files" controlsId={ids.left} onCollapse={() => toggle('left')} />
            <div className="min-h-0 flex-1 overflow-y-auto">{left}</div>
          </aside>
        ) : (
          <CollapsedSide side="left" title="Files" controlsId={ids.left} onExpand={() => toggle('left')} />
        )}

        <main className="relative h-full min-h-0 min-w-0 flex-1 bg-paper">{center}</main>

        {open.right ? (
          <aside id={ids.right} aria-label="Settings" className="flex w-80 shrink-0 flex-col border-l border-line bg-card">
            <PanelHeader title="Settings" controlsId={ids.right} onCollapse={() => toggle('right')} />
            <div className="min-h-0 flex-1 overflow-y-auto">{right}</div>
          </aside>
        ) : (
          <CollapsedSide side="right" title="Settings" controlsId={ids.right} onExpand={() => toggle('right')} />
        )}
      </div>

      {open.bottom ? (
        <section id={ids.bottom} aria-label="Status" className="flex h-48 shrink-0 flex-col border-t border-line bg-card">
          <PanelHeader title="Status" controlsId={ids.bottom} onCollapse={() => toggle('bottom')} extra={bottomExtra} />
          <div className="min-h-0 flex-1 overflow-y-auto">{bottom}</div>
        </section>
      ) : (
        <button
          type="button"
          onClick={() => toggle('bottom')}
          aria-expanded="false"
          aria-controls={ids.bottom}
          className="flex h-9 shrink-0 cursor-pointer items-center gap-3 border-t border-line bg-mist px-4 text-left hover:bg-card"
        >
          <span className="font-mono text-xs font-semibold uppercase tracking-wide text-ink">Status</span>
          {bottomExtra}
          <span className="ml-auto font-mono text-xs text-ink-muted">Show</span>
        </button>
      )}
    </div>
  )
}