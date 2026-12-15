// The menu that opens when you right-click a step: Open settings, Duplicate
// and Delete. It closes on Escape, on a click elsewhere, or after a choice.
import { useEffect, useRef } from 'react'
import { Copy, Settings2, Trash2 } from 'lucide-react'
import { useWorkflowStore } from '@/store/workflowStore'

export default function StepMenu({ menu, onClose }) {
  const ref = useRef(null)
  const selectNode = useWorkflowStore((s) => s.selectNode)
  const duplicateNode = useWorkflowStore((s) => s.duplicateNode)
  const deleteNode = useWorkflowStore((s) => s.deleteNode)
  const isTrigger = useWorkflowStore((s) => s.nodes.find((n) => n.id === menu.id)?.data.node_type === 'trigger')

  useEffect(() => {
    ref.current?.querySelector('button')?.focus()
    const close = (e) => {
      if (e.type === 'keydown' ? e.key === 'Escape' : !ref.current?.contains(e.target)) onClose()
    }
    window.addEventListener('keydown', close)
    window.addEventListener('pointerdown', close)
    return () => {
      window.removeEventListener('keydown', close)
      window.removeEventListener('pointerdown', close)
    }
  }, [onClose])

  const item = 'flex w-full cursor-pointer items-center gap-2 rounded-md px-2.5 py-1.5 text-left text-sm text-ink hover:bg-mist focus-visible:bg-mist focus-visible:outline-none disabled:cursor-not-allowed disabled:opacity-50'
  const run = (fn) => () => {
    fn(menu.id)
    onClose()
  }
  return (
    <div
      ref={ref}
      role="menu"
      aria-label="Step options"
      className="absolute z-30 w-48 rounded-lg border border-line bg-card p-1 shadow-lg"
      style={{ left: menu.x, top: menu.y }}
    >
      <button type="button" role="menuitem" className={item} onClick={run(selectNode)}>
        <Settings2 size={15} aria-hidden="true" /> Open settings
      </button>
      <button
        type="button"
        role="menuitem"
        className={item}
        disabled={isTrigger}
        title={isTrigger ? 'A workflow has only one start step.' : undefined}
        onClick={run(duplicateNode)}
      >
        <Copy size={15} aria-hidden="true" /> Duplicate
        <kbd className="ml-auto text-xs text-ink-muted">Ctrl+D</kbd>
      </button>
      <button type="button" role="menuitem" className={`${item} text-error`} onClick={run(deleteNode)}>
        <Trash2 size={15} aria-hidden="true" /> Delete
        <kbd className="ml-auto text-xs text-ink-muted">Del</kbd>
      </button>
    </div>
  )
}