// The small toolbar at the top-left of the canvas: view (zoom and fit),
// layout (grid, snap, minimap, tidy up), history (undo and redo) and a "?"
// that lists the keyboard shortcuts. Grid, snap and minimap are remembered
// in this browser.
import { Panel, useReactFlow } from '@xyflow/react'
import { CircleHelp, Grid3x3, Magnet, Map as MapIcon, Maximize, Redo2, Undo2, WandSparkles, ZoomIn, ZoomOut } from 'lucide-react'
import { useWorkflowStore } from '@/store/workflowStore'

const GRID_NEXT = { dots: 'lines', lines: 'off', off: 'dots' }
const GRID_WORDS = { dots: 'Dots', lines: 'Lines', off: 'Off' }

const SHORTCUTS = [
  ['Ctrl + Z', 'Undo'],
  ['Ctrl + Shift + Z', 'Redo (Ctrl + Y works too)'],
  ['Ctrl + D', 'Duplicate the selected step'],
  ['Delete', 'Delete the selected step or wire'],
  ['Right-click a step', 'More options'],
  ['Shift + 1', 'Fit everything on screen'],
  ['?', 'Show or hide this list'],
]

function ToolButton({ label, onClick, active = false, disabled = false, children }) {
  return (
    <button
      type="button"
      onClick={onClick}
      disabled={disabled}
      title={label}
      aria-label={label}
      aria-pressed={active || undefined}
      className={`flex h-8 min-w-8 cursor-pointer items-center justify-center gap-1 rounded-md px-1.5 text-ink transition hover:bg-mist focus-visible:outline-2 focus-visible:outline-accent disabled:cursor-not-allowed disabled:opacity-35 disabled:hover:bg-transparent ${
        active ? 'bg-mist text-accent' : ''
      }`}
    >
      {children}
    </button>
  )
}

const Divider = () => <span className="mx-0.5 h-5 w-px bg-line" aria-hidden="true" />

function ShortcutsPanel({ onClose }) {
  return (
    <div role="dialog" aria-label="Keyboard shortcuts" className="mt-2 w-72 rounded-lg border border-line bg-card p-3 shadow-lg">
      <div className="mb-2 flex items-center justify-between">
        <p className="text-sm font-semibold text-ink">Keyboard shortcuts</p>
        <button type="button" onClick={onClose} className="cursor-pointer text-xs text-accent hover:underline">
          Close
        </button>
      </div>
      <dl className="space-y-1.5 text-sm">
        {SHORTCUTS.map(([keys, what]) => (
          <div key={keys} className="flex items-start justify-between gap-3">
            <dt>
              <kbd className="rounded border border-line bg-mist px-1.5 py-0.5 font-mono text-xs text-ink">{keys}</kbd>
            </dt>
            <dd className="text-right text-ink-muted">{what}</dd>
          </div>
        ))}
      </dl>
    </div>
  )
}

export default function CanvasToolbar({ showHelp, setShowHelp }) {
  const { zoomIn, zoomOut, fitView } = useReactFlow()
  const prefs = useWorkflowStore((s) => s.prefs)
  const setPref = useWorkflowStore((s) => s.setPref)
  const tidyUp = useWorkflowStore((s) => s.tidyUp)
  const undo = useWorkflowStore((s) => s.undo)
  const redo = useWorkflowStore((s) => s.redo)
  const canUndo = useWorkflowStore((s) => s.history.past.length > 0)
  const canRedo = useWorkflowStore((s) => s.history.future.length > 0)
  const hasSteps = useWorkflowStore((s) => s.nodes.length > 1)

  return (
    <Panel position="top-left">
      <div role="toolbar" aria-label="Canvas tools" className="flex items-center gap-0.5 rounded-lg border border-line bg-card p-1 shadow-sm">
        <ToolButton label="Zoom in" onClick={() => zoomIn({ duration: 200 })}>
          <ZoomIn size={16} />
        </ToolButton>
        <ToolButton label="Zoom out" onClick={() => zoomOut({ duration: 200 })}>
          <ZoomOut size={16} />
        </ToolButton>
        <ToolButton label="Fit everything on screen (Shift + 1)" onClick={() => fitView({ duration: 300, maxZoom: 1.1 })}>
          <Maximize size={16} />
        </ToolButton>
        <Divider />
        <ToolButton
          label={`Grid: ${GRID_WORDS[prefs.grid]}. Click for ${GRID_WORDS[GRID_NEXT[prefs.grid]]}`}
          active={prefs.grid !== 'off'}
          onClick={() => setPref('grid', GRID_NEXT[prefs.grid])}
        >
          <Grid3x3 size={16} />
          <span className="text-xs">{GRID_WORDS[prefs.grid]}</span>
        </ToolButton>
        <ToolButton label={prefs.snap ? 'Snap to grid: on' : 'Snap to grid: off'} active={prefs.snap} onClick={() => setPref('snap', !prefs.snap)}>
          <Magnet size={16} />
        </ToolButton>
        <ToolButton label={prefs.minimap ? 'Hide the minimap' : 'Show the minimap'} active={prefs.minimap} onClick={() => setPref('minimap', !prefs.minimap)}>
          <MapIcon size={16} />
        </ToolButton>
        <ToolButton
          label="Tidy up: line the steps up in the order they run"
          disabled={!hasSteps}
          onClick={() => {
            tidyUp()
            setTimeout(() => fitView({ duration: 300, maxZoom: 1.1 }), 50)
          }}
        >
          <WandSparkles size={16} />
          <span className="text-xs">Tidy up</span>
        </ToolButton>
        <Divider />
        <ToolButton label="Undo (Ctrl + Z)" disabled={!canUndo} onClick={undo}>
          <Undo2 size={16} />
        </ToolButton>
        <ToolButton label="Redo (Ctrl + Shift + Z)" disabled={!canRedo} onClick={redo}>
          <Redo2 size={16} />
        </ToolButton>
        <Divider />
        <ToolButton label="Keyboard shortcuts (?)" active={showHelp} onClick={() => setShowHelp(!showHelp)}>
          <CircleHelp size={16} />
        </ToolButton>
      </div>
      {showHelp && <ShortcutsPanel onClose={() => setShowHelp(false)} />}
    </Panel>
  )
}