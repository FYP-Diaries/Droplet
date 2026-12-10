// A "hold" piece: a white box with a flat border, and an optional ink header bar.
// The editor's left, right and bottom bars (Step 1c) are built from this.
export default function Panel({ title, actions, children, className = '', bodyClassName = 'p-4' }) {
  return (
    <section className={`hold bg-card ${className}`}>
      {title && (
        <header className="flex items-center justify-between border-b border-line px-4 py-2">
          <h2 className="font-mono text-xs font-semibold uppercase tracking-wide text-ink">{title}</h2>
          {actions}
        </header>
      )}
      <div className={bodyClassName}>{children}</div>
    </section>
  )
}